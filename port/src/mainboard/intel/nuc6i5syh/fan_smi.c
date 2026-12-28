/* SPDX-License-Identifier: GPL-2.0-only */

/*
 * Fan control in SMM for the Intel NUC6i5SYB (ITE IT8607E HWM, PWM2).
 *
 * The PCH TCO timer is used as a ~1.2 s periodic SMI source.  Every TCO
 * timeout reads the CPU temperature from MSR_IA32_THERM_STATUS (and the
 * package sensor) and runs the same quiet EMA/curve logic as the former
 * nuc-fan.service, writing the PWM duty directly to the IT8607 HWM.
 *
 * The TCO timer is armed from mainboard_smi_finalize() (coreboot's
 * APM_CNT_FINALIZE SMI) and stopped again in mainboard_smi_sleep().
 */

#include <acpi/acpi.h>
#include <arch/io.h>
#include <commonlib/helpers.h>
#include <cpu/x86/msr.h>
#include <cpu/x86/smm.h>
#include <delay.h>
#include <intelblocks/tco.h>
#include <southbridge/intel/common/tco.h>
#include <stdbool.h>
#include <stdint.h>
#include <types.h>

#define HWM_INDEX	0x0A45
#define HWM_DATA	0x0A46
#define HWM_PWM2_DUTY	0x6B

#define MSR_THERM_STATUS		0x19C
#define MSR_PKG_THERM_STATUS		0x1B1
#define MSR_TEMP_TARGET			0x1A2

/* Temperatures are kept in 0.1 °C units to avoid floating point in SMM. */
#define FAN_ON_TEMP10		650
#define FAN_OFF_TEMP10		600
#define FAN_SAFETY_TEMP10	820
#define DUTY_START		44
#define DUTY_STEP		8

/* TCO ticks are 0.6 s; TMR = 2 -> one SMI every ~1.2 s. */
#define TCO_PERIOD_TICKS	2
#define MIN_ON_TICKS		13	/* ~15.6 s */

static const s16 fan_curve[][2] = {
	{ 650, DUTY_START },
	{ 700, 60 },
	{ 740, 80 },
	{ 780, 112 },
	{ 820, 160 },
	{ 860, 216 },
	{ 900, 255 },
};

static s32 ema10;
static u32 ticks;
static u32 on_tick;
static u8 duty;
static bool fan_on;

static void hwm_write(u8 reg, u8 val)
{
	outb(reg, HWM_INDEX);
	udelay(2);
	outb(val, HWM_DATA);
	udelay(2);
}

static int cpu_temp_c(void)
{
	msr_t target = rdmsr(MSR_TEMP_TARGET);
	msr_t core = rdmsr(MSR_THERM_STATUS);
	msr_t pkg = rdmsr(MSR_PKG_THERM_STATUS);
	int tjmax = (target.lo >> 16) & 0xff;
	int t_core, t_pkg, t;

	if (tjmax == 0)
		tjmax = 100;

	t_core = tjmax - ((core.lo >> 16) & 0x7f);
	t_pkg = tjmax - ((pkg.lo >> 16) & 0x7f);
	t = t_core;
	if (t_pkg > t && t_pkg <= 120)
		t = t_pkg;
	return t;
}

static u8 target_duty(s32 t10)
{
	size_t i;

	if (t10 <= fan_curve[0][0])
		return fan_curve[0][1];

	for (i = 0; i < ARRAY_SIZE(fan_curve) - 1; i++) {
		s32 t0 = fan_curve[i][0], t1 = fan_curve[i + 1][0];
		s32 d0 = fan_curve[i][1], d1 = fan_curve[i + 1][1];

		if (t10 <= t1)
			return d0 + ((t10 - t0) * (d1 - d0) + (t1 - t0) / 2) /
				    (t1 - t0);
	}
	return fan_curve[ARRAY_SIZE(fan_curve) - 1][1];
}

static void fan_update(void)
{
	s32 t10 = cpu_temp_c() * 10;
	u8 new_duty = duty;

	/* EMA with alpha ~0.15 per tick. */
	ema10 += ((t10 - ema10) * 3) / 20;
	ticks++;

	if (!fan_on) {
		if (ema10 >= FAN_ON_TEMP10 || t10 >= FAN_SAFETY_TEMP10) {
			fan_on = true;
			on_tick = ticks;
			new_duty = DUTY_START;
		}
	}

	if (fan_on) {
		if (ema10 <= FAN_OFF_TEMP10 && t10 <= FAN_ON_TEMP10 &&
		    (ticks - on_tick) >= MIN_ON_TICKS) {
			fan_on = false;
			new_duty = 0;
		} else {
			s32 ctrl = ema10;
			u8 tgt;

			if (t10 >= FAN_SAFETY_TEMP10 && t10 > ctrl)
				ctrl = t10;
			tgt = target_duty(ctrl);
			if (tgt > new_duty)
				new_duty = MIN(tgt, new_duty + DUTY_STEP);
			else if (tgt < new_duty)
				new_duty = MAX(tgt, new_duty - DUTY_STEP);
		}
	}

	if (new_duty != duty) {
		duty = new_duty;
		hwm_write(HWM_PWM2_DUTY, duty);
	}
}

static void tco_timer_stop(void)
{
	u16 cnt = tco_read_reg(TCO1_CNT);

	cnt |= TCO1_TMR_HLT;
	tco_write_reg(TCO1_CNT, cnt);
	tco_reset_status();
}

static void tco_timer_start(void)
{
	tco_reset_status();
	tco_write_reg(TCO_TMR, TCO_PERIOD_TICKS);
	tco_write_reg(TCO_RLD, 1);
	u16 cnt = tco_read_reg(TCO1_CNT);
	cnt &= ~TCO1_TMR_HLT;
	tco_write_reg(TCO1_CNT, cnt);
}

/* Called once from coreboot's APM_CNT_FINALIZE SMI, before the payload. */
void mainboard_smi_finalize(void)
{
	ema10 = cpu_temp_c() * 10;
	ticks = 0;
	on_tick = 0;
	duty = 0;
	fan_on = false;

	/* Safe state: fan off until the first temperature decision. */
	hwm_write(HWM_PWM2_DUTY, 0);
	tco_timer_start();
	if (ema10 >= FAN_ON_TEMP10)
		fan_update();
}

/* Called from the TCO timeout SMI (~every 1.2 s). */
void mainboard_smi_tco_timeout(void)
{
	fan_update();
	tco_write_reg(TCO_RLD, 1);
}

void mainboard_smi_sleep(u8 slp_typ)
{
	if (slp_typ >= ACPI_S3)
		tco_timer_stop();
}
