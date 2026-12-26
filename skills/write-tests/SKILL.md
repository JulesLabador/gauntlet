---
name: write-tests
description: Pick the cheapest test that proves a behaviour, and write it on fakes. Use before writing, converting or deleting any test, when a test suite is slow or flaky, or when deciding what a UI or end-to-end test should cover.
---

# write-tests

A test proves one behaviour at the **lowest tier** that can see it, on in-memory fakes, fast enough to run on every change. Run this before writing a test, and again over a whole suite when it is slow.

## 1. Find where the behaviour lives

Name the behaviour as a rule ("a show already on the list is not offered again"), then find the code that decides it.

- It decides in a model, service, view model or hook: go to step 2.
- It decides in a view, screen or component: move the rule into a view model, hook, model or service first, leaving the view to render the result. Then go to step 2. A rule a unit test cannot reach is a seam in the wrong place, not a reason for a UI test.

## 2. Pick the tier

Take the first tier that can see the behaviour:

1. **Unit test**: rules, state transitions, filtering, copy choices, ordering, error handling. The default. Drive the view model, hook or service with fakes and assert on its state.
2. **Integration test**: two real pieces meeting at a seam (a query against an in-process database, a parser against a real fixture file, a migration). Still no network.
3. **UI test**: only what a running UI alone can show:
   - focus and keyboard (clearing a field keeps the keyboard up)
   - layout under scroll or size (a toolbar stays pinned and tappable)
   - accessibility at extreme text sizes (nothing runs off screen)
   - system entry points (a link or push opens the right screen, cold and warm)

A UI test that taps a control and asserts the control is selected proves nothing the framework does not already guarantee. Drop it.

A screen or page test that draws the whole screen is a **wiring test**: one per flow, proving the pieces are joined (a tap reaches the save, and the result is drawn). A rule proved at a lower tier is proved once, there.

**Done** when every behaviour has a named tier, and every UI test on the list names which of the four kinds above it is.

## 3. Check what already proves it

Search the existing tests for the rule before writing one. Slow suites are usually duplicates: a UI test re-checking a rule a unit test already covers. When the lower tier already proves it, delete the higher-tier test and name the covering test in the commit.

- **One test per rule.** Rows of a table test are different rules; several inputs that take the same branch are one row.
- **A test sits beside the code that decides the rule,** in that file's own test file, even when a larger test file for the screen is already open. A test that draws a whole screen to check a timer or a save order is at the wrong tier.
- **A review or QA finding gets its test at the tier of its fix.** A fix in a service gets a service test.

## 4. Write it on fakes

Every test, UI tests included, runs on fakes:

- **No real accounts, backend or live data.** No signing in as a dev account, no waiting on a network response, no writes that later need undoing.
- **One fake set, shared.** Unit tests and the app's fake mode use the same fakes, one per service protocol. When the app needs them at runtime, they compile into debug builds and are stripped from release builds by file name.
- **One fake-backend launch mode for UI tests.** A single launch argument makes the app's composition root build every service from fakes, seeded with a signed-in user and enough sample data to fill the screens the tests visit. Third-party SDKs (analytics, crash reporting, purchases) stay unstarted, or run on a fake client. A second argument picks a starting state, such as signed in or signed out.
- **Realistic seed data.** Seed every field a rule reads. Fake data missing a field silently changes the path under test: shows without genres skip a genre pre-selection and leave a step's Continue button hidden.
- **Every service through the composition root.** A view or view model that builds a live client itself (a search client, an auth service) cannot be faked. Route it through the dependency container first.

And every assertion must be able to fail:

- **Expected values come from outside the code under test.** Work them out by hand or from the spec. One computed by the code or its helpers passes whatever the code does.
- **No tests of a constant.** `expect(MAX_RETRIES).toBe(5)` only fails when someone changes it on purpose. Test the behaviour the constant drives.
- **Fake only boundaries:** the network, server calls, storage, time, analytics, error reporting. The project's own modules run for real. How many times a boundary was called is behaviour (a save sent twice is a bug). How often, or in what order, the project's own functions ran is implementation: a speed concern gets a measurement, and a test only for a result a user can see.
- **Two edits.** Break the behaviour (a wrong value, a skipped or doubled save): the test fails. Change the internals and keep every result: the test passes. Keep a test that meets both.
- **Assert on what the code did, never on the fake.** A test that checks only that a fake returned what it was told to tests the fake.
- **No test-only methods on production code.** Helpers a test needs live in test code.
- **Wait on a condition, never a fixed delay,** in any async test: poll for the state you need, with a timeout. A fixed delay is allowed only after that state holds, with a comment saying why.

## 5. Keep UI tests tight

- Launch with the fake-backend argument and any starting state; never navigate through a real sign-in.
- Wait on elements with short timeouts (about 10 seconds) and never sleep. A long wait is a sign the test still hits something live.
- Cap each test's run time (on Xcode, `-test-timeouts-enabled YES -default-test-execution-time-allowance 180`) so a stuck test fails instead of hanging the run.
- Put helper harnesses that are not tests (screenshot capture, store-kit shots) in their own scheme or project, run by hand.

## 6. Split the runs

- **Everyday run**: unit and integration tests only. This is the default scheme, the pre-commit loop and CI on every push.
- **UI suite**: its own scheme, test plan or project, run before a release and on demand.

## 7. Verify and report

Run both suites and time them. Report pass counts, the measured test time of each suite, and the slowest UI test. A fake-data gap that fails a UI test is a test-data fix, so fix the seed data, not the app.

**Done** when the everyday run holds only unit and integration tests, no test touches a real account or the network, and both suites passed with their times reported.
