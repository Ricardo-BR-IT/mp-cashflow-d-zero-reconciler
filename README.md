# MP-Cashflow-D-Zero-Reconciler (MERCADOPAGO)

Automates the reconciliation of net settlement amounts by cross-referencing IPN webhooks against D+0, D+14, and D+30 liberation schedules to identify fee discrepancies and missing payouts. It provides a real-time dashboard for cash-flow forecasting based on actual transaction release dates.

- **Live Cloud Console & OAuth Install:** https://www.cronorio.com.br/platform-hub/apps/mercadopago/mp-cashflow-d-zero-reconciler
- **REST Execution Endpoint:** `https://www.cronorio.com.br/platform-hub/api/mercadopago/mp-cashflow-d-zero-reconciler/execute`
- **Webhook Receiver:** `https://www.cronorio.com.br/platform-hub/webhooks/mercadopago/mp-cashflow-d-zero-reconciler`
- **Commercial License (Stripe / PIX):** https://www.cronorio.com.br/venture-studio/apps/mp-cashflow-d-zero-reconciler/checkout.php?plan=Pro&amount=79

## Run Tests Locally
```bash
pytest test_handler.py -v
```
