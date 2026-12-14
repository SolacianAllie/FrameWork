"""The native panel asks for SteamVR's laser only through its LaserGate.

MakeOverlaysInteractiveIfVisible on a visible overlay takes the controllers away from the game, so
FrameWork's surfaces set it only while the user aims at them (LaserGate), never just for being shown.
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_source import overlay_source  # noqa: E402

SOURCE = overlay_source()


def gate_body():
    start = SOURCE.index('class LaserGate {')
    end = SOURCE.index('\n};\n', start)
    return SOURCE[start:end]


class NativeLaserGateTest(unittest.TestCase):
    def test_only_the_gate_sets_the_interactive_flag(self):
        body = gate_body()
        outside = SOURCE.replace(body, '')
        self.assertNotRegex(outside, r'SetOverlayFlag\([^;]*MakeOverlaysInteractiveIfVisible')
        self.assertRegex(body, r'SetOverlayFlag\([^;]*MakeOverlaysInteractiveIfVisible, true\)')
        self.assertRegex(body, r'SetOverlayFlag\([^;]*MakeOverlaysInteractiveIfVisible, false\)')

    def test_every_laser_surface_feeds_the_gate(self):
        # The main panel, the Command Bar and the wrist's surfaces are offered to the gate each frame.
        self.assertIn('surfaces.push_back({handle, "the panel"})', SOURCE)
        self.assertIn('surfaces.push_back({stripHandle, "the Command Bar"})', SOURCE)
        self.assertIn('wrist.laserSurfaces(surfaces);', SOURCE)
        self.assertIn('visor.laserSurfaces(surfaces);', SOURCE)
        self.assertIn('keyboardDock.laserSurfaces(surfaces);', SOURCE)
        self.assertIn('laserGate.update(surfaces,', SOURCE)
        # SteamVR's own laser events keep it on while it is in use (the keyboard uses one input
        # surface throughout the drag).
        self.assertEqual(len(re.findall(r'(laserGate|gate->)\.?note\(', SOURCE)), 7)
        self.assertIn('out.push_back({pointer, "the keyboard\'s resize grip"});', SOURCE)

    def test_the_visor_takes_the_laser_only_while_interaction_is_on(self):
        start = SOURCE.index('void laserSurfaces(std::vector<LaserGate::Surface> &out) const {\n    if (armed')
        body = SOURCE[start:start + 300]
        self.assertIn('if (armed && buttonShown)', body)
        self.assertIn('if (armed && barShown)', body)
        self.assertIn('if (armed && panelShown)', body)

    def test_gate_aims_from_the_controller_tip(self):
        body = gate_body()
        self.assertIn('GetComponentState(model, "tip"', body)
        self.assertIn('ComputeOverlayIntersection', body)



class BracerRetractTests(unittest.TestCase):
    def test_closing_a_module_leaves_the_arm_out(self):
        # Only the Bracer button retracts the arm, unless the wearer chose otherwise.
        start = SOURCE.index('void test(const QJsonObject &request)')
        body = SOURCE[start:SOURCE.index('\n  }\n', start)]
        self.assertIn('if (page.isEmpty()) { wanted.clear(); activePage.clear(); }', body)
        self.assertNotIn('expanded = false; wanted.clear(); }', body)
        self.assertIn('void closeModule() { wanted.clear(); activePage.clear(); }', SOURCE)

    def test_retracting_by_itself_is_opt_in(self):
        self.assertIn('bool retractAway = false;', SOURCE)
        self.assertIn('float retractAfter = 0.0f;', SOURCE)
        self.assertIn('{"retractAfter", &WristSettings::retractAfter, 0, 600}', SOURCE)
        self.assertIn('settings.retractAway && unseen>1500', SOURCE)
        self.assertIn('settings.retractAfter>0 && idle>', SOURCE)
        # The timer waits while a module is open or something is held or touched.
        self.assertIn("grab != Grab::None || holding != Hold::None || !wanted.isEmpty() || railNear || keyboardUp) sinceActive.restart();",
                      SOURCE)
        # A keyboard up is use: the Bracer never retracts (taking the keyboard with it) under it.
        self.assertIn('if (!expanded || menuShow || keyboardUp) sinceViewed.restart();', SOURCE)


if __name__ == '__main__':
    unittest.main()
