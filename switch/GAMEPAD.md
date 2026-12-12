# Switch input

The Horizon window backend translates controller and touch input into window events. These are the default bindings in [the controller table](winit-horizon/src/platform/horizon.rs). Test them on hardware before relying on them.

| Control | Event |
| --- | --- |
| Left stick | Move the pointer |
| A / B | Left / right mouse button |
| L | Faster pointer and Shift |
| R | Ctrl |
| + | Escape, or open the keyboard while editing text |
| − | F10 |
| Touch | Pointer and left click |

The backend also exposes pan gestures, right-stick camera samples and shortcut keys. Actions that depend on engine-side controller support or user bindings may be unavailable. The Album guide accepts B or + to leave. The core diagnostic counts A presses and exits with +.
