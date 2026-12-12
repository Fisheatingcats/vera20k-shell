#pragma once
// Host tests use a fixed heap sample. Only the Switch build uses newlib.
struct mallinfo { int arena, uordblks, fordblks, keepcost; };
