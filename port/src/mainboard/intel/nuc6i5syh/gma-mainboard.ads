-- SPDX-License-Identifier: GPL-2.0-or-later

with HW.GFX.GMA;
with HW.GFX.GMA.Display_Probing;

use HW.GFX.GMA;
use HW.GFX.GMA.Display_Probing;

private package GMA.Mainboard is

   -- NUC6i5SYB: one HDMI 1.4b and one mini-DisplayPort 1.2.
   -- The exact DDI mapping is not documented; probe HDMI first on every
   -- DDI and keep the DP alternatives as fallbacks.
   ports : constant Port_List :=
     (HDMI1,
      DP1,
      HDMI2,
      DP2,
      HDMI3,
      DP3,
      others => Disabled);

end GMA.Mainboard;
