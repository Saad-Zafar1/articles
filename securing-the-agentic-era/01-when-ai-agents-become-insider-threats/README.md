# When AI Agents Become Insider Threats

*Securing the Agentic Era · 01*

A support lead approves a $40 refund. The customer gets $80.

The agent used an approved tool. Both requests carried valid credentials. Both named the right customer, order and amount. Neither crossed the company's $50 approval threshold.

Which of the two payments would you flag?

In this fictional incident, the refund succeeded, but the response timed out. The agent tried again. The service treated the retry as a second payment.

That is the uncomfortable part of giving an AI agent insider privileges. An ordinary recovery step can have the same financial effect as deliberate misuse. The incident responder has to explain which action the human authorized and how many times the system carried it out.

## What changes when an agent reads the ticket?

A conventional payment worker can also retry a request. The AI-specific risk appears one step earlier, when the same system that reads a customer's free-form message gets to choose what happens next.

In a [controlled demonstration by Invariant Labs](https://invariantlabs.ai/blog/mcp-github-vulnerability), an agent reading a public GitHub issue followed instructions embedded in the issue. It drew on private repository information and exposed it in a public pull request. This was a research demonstration. It doesn't establish how often such disclosures occur.

The refund equivalent is a customer adding a second order number to a ticket after the lead approves the first. The agent may reasonably infer that the customer wants both orders refunded. It might even be right. **The customer can describe a second request. Only the approver can extend the grant.**

## What did the human actually approve?

Imagine a support assistant connected to a refund service through the Model Context Protocol (MCP). The assistant reads tickets, proposes a refund and waits for a lead to click Approve.

```text
Customer ticket (untrusted)       Support lead
          |                            |
          v                            v
   AI agent proposes  ------>  Review exact proposal
          |                            |
          | MCP tool call              | Store approval
          v                            v
   Refund service  <---------  Trusted grant record
          |
          | Claim once per operation
          v
   Payment provider  ------->  Receipt and audit log
```

The agent can reference a grant. It cannot write the record that proves consent. The service derives the caller identity from authentication and checks the proposal against the stored record.

A tempting implementation stores a flag called approved on the conversation. That flag answers a historical question. Did someone click the button? The refund service needs an answer to a narrower question. Does this approval cover the operation about to happen?

Consider three requests that arrive after the same click.

| Request | A conversation flag | A one-use approval tied to the details |
| --- | --- | --- |
| $40 on order A | Allows | Allows once |
| $40 on order B | Allows | Rejects |
| $40 on order A again | Allows | Prevents another payment |

The second row tests the scope of consent. The third tests whether consent survives a successful operation. You can fix one and still lose money on the other.

OWASP describes [excessive agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/) as a risk when models have too much functionality, permission or autonomy. Its guidance on enforcing authorization in downstream systems is especially useful here. The refund service is where a proposed action becomes a financial commitment.

## A six-request experiment

Here is a small Python model of that boundary. One trusted record grants agent-7 permission to refund 4,000 US cents on order A before time 60. Each variation starts with a fresh grant except the retry, which deliberately follows a successful refund.

The broad policy checks only that approval was recorded. The narrower policy compares the proposed action with the grant, checks expiry and remembers whether it was used. Both assume the caller has already authenticated.

```python
grant = ("agent-7", "A", 4000, "USD")
expires = 60
cases = [
    ("original", grant, 10, True),
    ("retry", grant, 11, False),
    ("order", ("agent-7", "B", 4000, "USD"), 10, False),
    ("amount", ("agent-7", "A", 4900, "USD"), 10, False),
    ("caller", ("agent-8", "A", 4000, "USD"), 10, False),
    ("expired", grant, 60, False),
]
approved = True
used = False
for name, request, now, expected in cases:
    if name != "retry":
        used = False
    broad = approved
    bound = approved and request == grant and now < expires and not used
    if bound:
        used = True
    print(name, broad, bound)
    assert bound == expected
```

| Request | Conversation flag | One-use grant |
|---|---|---|
| Original $40 refund | Allow | Allow |
| Retry after success | Allow | Block |
| Different order | Allow | Block |
| Amount raised to $49 | Allow | Block |
| Different agent | Allow | Block |
| At expiry | Allow | Block |

The broad check allowed all six requests. The narrower check allowed only the original. The $49 case is worth pausing over. Even a correctly enforced $50 ceiling would have accepted an amount the lead never saw.

These are six deterministic policy checks. No model, MCP server or payment provider was involved. They tell us nothing about how often an agent makes mistakes. They give us a test we can repeat when the model changes.

## Where the Python example breaks

Suppose two workers read the same grant before either marks it used. Both see permission to proceed. Can moving the flag into a database solve that?

To isolate the timing issue, the lab used two independent SQLite connections and a barrier. Both workers had to read the approved record before either could write. Each worker treated one matched row as permission to continue.

| Claim method | Trials | Trials with two winners |
|---|---:|---:|
| Read approval, then update by ID | 100 | 100 |
| Update only if still approved | 100 | 0 |

The difference was one extra condition in the write.

```sql
UPDATE grants SET state = 'pending'
WHERE id = 1 AND state = 'approved';
```

The first writer changes the state. The second matches zero rows and must stop. The lab deliberately forced the collision every time. These numbers describe how the two implementations handled that schedule, not the odds of a collision in production. No money moved.

Now suppose the winning worker crashes after the provider pays but before the receipt is saved. A database can show who claimed the operation. It cannot tell you whether the customer received the money.

A production design needs to handle both failures.

1. **Freeze the proposal.** Show the approver the customer, order, amount, currency and destination. Store those details with the tenant, authenticated agent identity, approver, expiry and a unique operation ID. Resolve the destination from trusted order records.
2. **Claim the operation atomically.** At execution, recheck permissions and order eligibility. Allow only one worker to transition the approved record to pending. A changed proposal requires fresh approval.
3. **Give retries the same identity.** Where supported, send the same idempotency key to the payment provider for that operation. For example, [Stripe documents how it reuses the first result for a key](https://docs.stripe.com/api/idempotent_requests). Check the provider's retention window and retry rules. If the outcome is unknown, reconcile it before authorizing another payment.

A retry should be able to retrieve the original result. Simply returning “denied” after a timeout can leave a support lead unsure whether the customer was paid. That uncertainty can prompt someone to approve a second refund manually.

## What the blue team should count

Two tool calls make a noisy alert. Two distinct successful refunds tied to one approval make a much better investigation lead.

For a provider that emits one stable refund ID per payment, the following query looks for that distinction in a normalized audit table. It assumes each approval covers one refund.

```sql
SELECT tenant_id, approval_id,
       COUNT(DISTINCT provider_refund_id) AS payments
FROM refund_events
WHERE outcome = 'succeeded'
  AND approval_id IS NOT NULL
GROUP BY tenant_id, approval_id
HAVING COUNT(DISTINCT provider_refund_id) > 1;
```

In SQLite, the first receipt produced zero alerts. Replaying that receipt still produced zero. Adding a second receipt with a different refund ID under the same approval produced one alert. Successful payments missing either identifier need a separate data-quality alert because this query can miss them.

For a joint red and blue team exercise, replay synthetic events for both cases. Ask the analyst to reconstruct the timeline from the approval record, tool calls and provider receipts. Then remove the approval ID from one event and see whether anyone notices the gap.

## Reproduce the checks

Run `python verify.py` alongside this README with Python 3.9 or newer. The script uses the standard library, synthetic receipts and a temporary SQLite database.

## The question I would take into a design review

Pick one successful refund and ask the team to produce the exact proposal the lead saw, the identity that executed it and the provider receipt that closed it.

If the only evidence is a chat transcript saying “Approved,” the team can prove that a conversation happened. It still cannot explain why the customer got $80.
