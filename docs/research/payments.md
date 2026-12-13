# Payments: what's possible (M16.2, D-028)

_Checked 2026-12-13 by Claude Code (web search). Fees and country lists change: check again before taking real money._

**The question:** how a student or an organization upgrades to premium (D-027), for a team in Algeria with no registered company and no budget.

## What we found

| Option | Works from Algeria? | Needs | Test mode | Cost |
|---|---|---|---|---|
| **Chargily Pay V2** (Algerian gateway) | Yes: EDAHABIA (Algérie Poste) and CIB cards, the cards students actually have | A merchant account; live payments need the business's legal documents | Yes: its own test address and keys, no real money ([API reference](https://dev.chargily.com/pay-v2/introduction.md)) | No setup or monthly fee reported; a per-payment fee by plan, card fees follow SATIM and the bank ([third-party article](https://algeriatech.news/?p=22359), no official rate card found). Payments held 48 h ([terms](https://chargily.com/business/pay/term)) |
| **SATIM / CIB directly** | Yes | A company, a bank contract and certification | Bank test environment, slow to get | Bank fees; months of paperwork |
| **Stripe** | Not as a seller: Algeria isn't on the list we found ([cross-border payouts changelog](https://docs.stripe.com/changelog/clover/2025-12-15/cross-border-payouts-new-countries)) | — | — | — |
| **Merchant of record** (Lemon Squeezy, Polar, Paddle) | Payouts to Algeria are listed by [Lemon Squeezy](https://docs.lemonsqueezy.com/help/getting-started/supported-countries) and [Polar](https://polar.sh/docs/merchant-of-record/supported-countries.md); [Paddle](https://www.paddle.com/help/start/account-verification/which-countries-are-supported-by-paddle) unclear | An account; they handle tax | Yes | About 5 % + fees. The catch: buyers need an international card, which few Algerian students have |
| **Activation codes** (ours) | Yes | Nothing: the team creates codes; whoever pays (a student by BaridiMob/CCP transfer, or a pilot partner buying a batch) gets one | Not needed: no money passes through the app | None |

## Options for D-028

1. **Activation codes now; Chargily Pay later** (recommended). The app gets a code-redemption flow: a platform admin creates codes (plan, length, how many uses), a user or an organization redeems one and is premium until its end date. Payment happens outside the app during pilots (transfer, or a partner pays for a batch). When there is a registered business, a Chargily checkout and webhook can grant premium the same way (a paid checkout issues and redeems a code). *For:* works today, no company, no fees, fits pilots where a university or employer pays for its students. *Against:* manual; no self-service card payment in the demo.
2. **Chargily Pay in test mode now.** A real checkout page with test cards and a signed webhook. *For:* the demo shows a real Algerian card payment flow. *Against:* can't go live without a business; webhook security and test keys to manage; fees not confirmed; work that pilots can't use.
3. **A merchant of record** (Lemon Squeezy or Polar). *For:* handles tax and invoices, pays out to Algeria. *Against:* local students can't pay with EDAHABIA/CIB; high fees.

**Recommendation:** 1. It is the only option that works for real pilots now, and Chargily can be added later without changing how premium is granted.
