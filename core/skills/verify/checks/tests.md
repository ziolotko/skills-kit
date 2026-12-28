# When tests don't pass

1. **Read the test before the code**: what does it promise, and is that still what the author wants?
2. **Whose fault is it?**
   - **The code**: the promise is right and was broken. That is a bug; say what a person using it would notice.
   - **The test**: what it promises was changed on purpose. Name the decision that changed it, and only then change the expectation; without such a decision, ask. Never bend an expectation to what the code happens to do.
   - **Neither**: it depends on time, order, the network or the simulator. Run it once more to know. When the second run passes, the test is flaky: report both runs, and don't call it passed.
3. **Nothing ran** (`didn't run`, or the output has no number of tests): the command found no tests. Look at the scheme or the test plan.

Never delete, skip or loosen a test to make it pass.
