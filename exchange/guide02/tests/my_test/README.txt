Custom test case: FIFO priority with partial fill and cancels.
Two buy limits rest at 100 (A1 for 5, A2 for 3). A sell limit (A3) for 6 at 100 fills A1 completely and partially fills A2 (1 share, leaving 2). Cancelling A1 is rejected (already filled); cancelling A2 removes its remaining 2 shares.
