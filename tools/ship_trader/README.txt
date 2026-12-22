Ship dealer catalogue
====================
python tools/ship_trader/check.py

Compiles the production catalogue, binding and input methods with the production
class declaration and UI/market doubles. Runs under x86 AddressSanitizer. Exercises
50 ships, every visible-to-catalogue mapping, rank/reputation sorting, original
market indices, selection outside the viewport, buy/double-click restrictions,
scrollbar endpoints, wheel routing and a one-ship market. SelectRow's 3D preview
and the engine's actual scrollbar rendering are not emulated by this harness.

The current layout keeps three visible rows; wheel input moves one ship per notch,
not three-item pages. The catalogue has no three-ship cap. No FLUF dependency.

In-game smoke check:
* Visit a base whose market lists at least 5 valid ship packages.
* Scroll over names, icons and the bar; drag the thumb to the last ship.
* Select a ship, scroll it out of view, then buy: verify the same hull/package.
* Check locked and unaffordable packages, double click, current ship, cancel/reopen.
* Confirm description scrolling and 3D rotation remain independent of the list.
* Check a base with 1-3 ships: no scrollbar, all its ships visible.

Wing poses in the ship dealer and parking window
================================================
python -B tools/ship_trader/check_wings.py
python -B tools/ship_trader/check_wings.py --catalogue

Only these two windows call ShipViewControl::CreateWingButtons. The preview
starts folded [1] and [2] shows the last key of each Sc_launch extend channel.
Clicking does not reload the model, move the camera or change the player's ship.
Sc_force extend is absent on many models. Sc_extend wing runs in the opposite
direction and can have different endpoints. A bay door alone enables neither
button. The view owns the script even when only the mesh was cached.

The test uses the installed EngBase with real ship models and stand-ins for
the buttons. It checks visibility, selection, placement in the upper right
of the preview header, repeated clicks, a second independent instance,
and agreement with normal playback. Direct ApplyChannels sampled the tracks
without moving the joints. The view instead runs a zero-time MixerWalk on the
preview root and destroys the playback immediately. The test does not render
the full window or launch the game.

The catalogue option covers unique available CMPs from DATA/SHIPS/shiparch.ini.
Reports are in out/ship_parking/shipdealer/wing_preview/.

Animated wings in the equipment room
====================================
python -B tools/ship_trader/check_equipment_wings.py

The player ship on the pad owns its own playback. Sc_extend wing opens
in reverse and folds forward. Sc_launch extend often contains a long wait
before takeoff, so only ships lacking the wing track use that fallback.
The installed no_elite is one such example. The exact rh_elite archetype
is excluded on the pad because its wings would move through the floor.
The dealer and parking previews retain both static poses for rh_elite.

The equipment service gets a separate play button to the left of the
camera. The normal three slots remain available for camera, dealer and
repair. NavBar checks the active Equipment room for both display and clicks.
The same player ship can stay on a shared Deck or Planetscape while switching
between virtual services. A direct dealer shortcut on Deck leaves the wing
button hidden. The button uses the existing HUD wing icon and localized tips.
Yellow indicates motion in either direction and clears at the end of the clip.
The General tab sets the pose for new rooms. The landing sequence releases
the folded ship through its stop callback, including on skip.

The standalone check uses the installed animation engine, a stub room and
the player ship's wing methods. It compares joint matrices through opening,
reversal, replacement of the model, folding and the reset before launch.
It also loads the RU Omega-13 scene through Thorn.dll, checks the two timed
Rockford motions and the PlayerShip pose, and verifies that the room recovers
its pose after a scene. See docs/ru/mod_plugins.md for the ThornWings keys
and Pythonlancer overrides.
Run the layout check from the repository root with
python -B out/ship_parking/shipdealer/wing_preview/base_and_scenes/check_navbar.py
It groups the installed room configurations by layout and exercises the
client layout, visibility and click handlers with stand-in controls. It also
checks clicks during transitions and changes of ship ownership.
