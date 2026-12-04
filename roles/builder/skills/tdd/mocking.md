# When to Mock (Functional Core / Thin Edge)

**Never mock in the pure core.** Pass values—including timestamps, random seeds, config, and file contents—as plain arguments. If a core test needs a mock, `monkeypatch`, or stubbed clock/RNG, hidden edge coupling has leaked into the core; move the I/O to the edge and pass the value in.

## Pure Core + Effect Interpreters vs. Edge Fakes

1. **First: return a value or effect ADT that the edge interprets** (preferred).
   Core functions return plain data or tagged effect descriptions; unit tests assert the returned value directly, and workflow tests run a pure in-memory effect interpreter—zero mocks required.

   ```typescript
   // GOOD: pure core returns an effect value; no mock needed
   function chargeFor(order: Order): ChargeEffect {
     return { kind: "charge", amountCents: order.totalCents };
   }
   ```

2. **Edge adapters only: inject narrow ports for true external services.**
   Reserve fakes/stubs strictly for edge code crossing external boundaries you do not control (third-party payment/email APIs, external HTTP endpoints). Prefer local stand-ins (in-memory SQLite, temp dirs) over mocks for owned storage.

   ```typescript
   // GOOD (edge only): narrow per-operation adapter, no conditional mock routing
   type PaymentEdge = { readonly charge: (amountCents: number) => Promise<Result<Receipt, PaymentErr>> };
   ```

## Never Mock
- Pure core functions or your own internal modules
- Time or randomness (pass `now` / seeded RNG as arguments)
- Anything you control in-process
