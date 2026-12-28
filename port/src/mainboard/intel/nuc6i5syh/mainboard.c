/* SPDX-License-Identifier: GPL-2.0-only */

#include <arch/io.h>
#include <delay.h>
#include <device/device.h>

/*
 * ITE IT8607 Super I/O on the NUC6i5SYB (config port 0x2e under coreboot).
 *
 * LDN 0x0a is the Consumer IR receiver: IO 0x3e0, IRQ 10. The vendor BIOS
 * leaves it disabled; enabling it makes the Linux ite-cir driver bind.
 *
 * LDN 0x04 (HWM) and LDN 0x07 windows are also programmed like the vendor
 * BIOS; the PCH LPC generic I/O decode range 0x0a00..0x0a7f is required for
 * them to be reachable.
 */
static void sio_enter(void)
{
	outb(0x87, 0x2e);
	outb(0x01, 0x2e);
	outb(0x55, 0x2e);
	outb(0x55, 0x2e);
}

static void sio_leave(void)
{
	outb(0x02, 0x2e);
	outb(0x02, 0x2f);
}

static void sio_write(u8 reg, u8 val)
{
	outb(reg, 0x2e);
	outb(val, 0x2f);
}

/* IT8607 HWM index/data registers are at SIO HWM base (0x0a40) + 5/+6. */
static u8 hwm_read(u8 reg)
{
	outb(reg, 0x0a45);
	udelay(2);
	return inb(0x0a46);
}

static void hwm_write(u8 reg, u8 val)
{
	outb(reg, 0x0a45);
	udelay(2);
	outb(val, 0x0a46);
	udelay(2);
}

static void cir_sio_enable(void)
{
	sio_enter();

	/* Select logical device 0x0a (CIR). */
	outb(0x07, 0x2e);
	outb(0x0a, 0x2f);

	/* IO base 0x03e0, IRQ 10. */
	outb(0x60, 0x2e);
	outb(0x03, 0x2f);
	outb(0x61, 0x2e);
	outb(0xe0, 0x2f);
	outb(0x70, 0x2e);
	outb(0x0a, 0x2f);

	/* Activate the logical device. */
	outb(0x30, 0x2e);
	outb(0x01, 0x2f);

	sio_leave();
}

static void hwm_sio_enable(void)
{
	/* ITE IT8607 HWM / EC windows, same values as the stock BIOS. */
	sio_enter();

	sio_write(0x07, 0x04);
	sio_write(0x60, 0x0a);
	sio_write(0x61, 0x40);
	sio_write(0x62, 0x0a);
	sio_write(0x63, 0x30);
	sio_write(0x70, 0x09);
	sio_write(0x71, 0x02);
	sio_write(0x74, 0x04);
	sio_write(0x75, 0x04);
	sio_write(0x30, 0x01);

	sio_write(0x07, 0x07);
	sio_write(0x60, 0x0a);
	sio_write(0x61, 0x10);
	sio_write(0x62, 0x0a);
	sio_write(0x63, 0x00);
	sio_write(0x64, 0x0a);
	sio_write(0x65, 0x20);
	sio_write(0x71, 0x01);
	sio_write(0x72, 0x20);
	sio_write(0x73, 0x38);
	sio_write(0x75, 0x04);

	sio_leave();

	/*
	 * Start HWM monitoring and configure PWM2 as manual. FAN_CTL bit 7
	 * selects active-high PWM polarity (0 = off, 255 = full speed).
	 * Keep a safe 50% duty until the SMM fan controller takes over at the
	 * end of coreboot (mainboard_smi_finalize).
	 */
	u8 cfg = hwm_read(0x00);
	hwm_write(0x00, (cfg & 0x3e) | 0x01);
	hwm_write(0x13, hwm_read(0x13) | 0x70);	/* enable tachometers */
	hwm_write(0x14, 0x87);			/* fans on, active-high PWM */
	hwm_write(0x16, 0x00);			/* PWM2 manual mode */
	hwm_write(0x6b, 0x80);			/* safe 50% duty */
}

static void mainboard_init(struct device *dev)
{
	cir_sio_enable();
	hwm_sio_enable();
}

static void mainboard_enable(struct device *dev)
{
	dev->ops->init = mainboard_init;
}

struct chip_operations mainboard_ops = {
	.enable_dev = mainboard_enable,
};
