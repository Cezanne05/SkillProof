"use client";

import { useEffect, useState } from "react";
import { AlertCircle } from "lucide-react";

import { AppShell } from "@/components/AppShell";
import type { WalletSummary } from "@/components/AuthProvider";
import { ApiClientError, apiFetch } from "@/lib/api";

interface LedgerItem {
  id: string;
  tx_type: string;
  delta_minutes: number;
  reserved_delta_minutes: number;
  balance_after_minutes: number;
  reserved_after_minutes: number;
  idempotency_key: string;
  description: string;
  created_at: string;
}

interface LedgerPage {
  items: LedgerItem[];
  page: number;
  page_size: number;
  total: number;
}

function fmtMinutes(min: number): string {
  const hr = (min / 60).toFixed(min % 60 === 0 ? 0 : 1);
  return `${min} min (${hr} hr)`;
}

export default function WalletPage() {
  const [wallet, setWallet] = useState<WalletSummary | null>(null);
  const [ledger, setLedger] = useState<LedgerPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      apiFetch<WalletSummary>("/wallet"),
      apiFetch<LedgerPage>("/wallet/ledger?page=1&page_size=20"),
    ])
      .then(([w, l]) => {
        if (!active) return;
        setWallet(w);
        setLedger(l);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof ApiClientError ? err.message : "Could not load wallet information."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <AppShell title="Wallet & Ledger">
      {loading ? (
        <p className="text-sm text-slate-600" aria-busy="true">
          Loading wallet and ledger...
        </p>
      ) : error ? (
        <div
          className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900"
          role="alert"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      ) : wallet ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-[24px] bg-obsidian p-6 text-white transition-transform duration-200 hover:-translate-y-0.5">
              <p className="text-xs font-medium uppercase tracking-wide text-slate-300">
                Total Balance
              </p>
              <p className="mt-2 font-mono text-3xl font-semibold tabular-nums text-white">
                {wallet.balance_minutes} min
              </p>
              <p className="mt-1 text-xs text-slate-300">{fmtMinutes(wallet.balance_minutes)}</p>
            </div>
            <div className="sp-card sp-card-hover rounded-[24px] p-6">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                Reserved (Escrow)
              </p>
              <p className="mt-2 font-mono text-3xl font-semibold tabular-nums text-obsidian">
                {wallet.reserved_minutes} min
              </p>
              <p className="mt-1 text-xs text-slate-600">Held until both parties confirm</p>
            </div>
            <div className="rounded-[24px] bg-limeaccent p-6 text-obsidian transition-transform duration-200 hover:-translate-y-0.5">
              <p className="text-xs font-semibold uppercase tracking-wide text-obsidian/80">
                Available to Book
              </p>
              <p className="mt-2 font-mono text-3xl font-semibold tabular-nums text-obsidian">
                {wallet.available_minutes} min
              </p>
              <p className="mt-1 text-xs font-medium text-obsidian/85">
                1 credit = 60 integer minutes
              </p>
            </div>
          </div>

          <section className="rounded-2xl border border-slate-200/90 bg-white transition-all duration-200">
            <div className="border-b border-slate-200 px-5 py-4">
              <h2 className="text-sm font-semibold text-obsidian">Append-Only Ledger</h2>
              <p className="mt-0.5 text-xs text-slate-600">
                Transactions are immutable at the database level. Learning sessions never change
                skill scores.
              </p>
            </div>

            {!ledger || ledger.items.length === 0 ? (
              <p className="p-5 text-sm text-slate-600">No ledger entries yet.</p>
            ) : (
              <div
                className="overflow-x-auto"
                tabIndex={0}
                role="region"
                aria-label="Ledger transactions"
              >
                <table className="min-w-full divide-y divide-slate-200 text-sm">
                  <caption className="sr-only">Time-credit ledger transactions</caption>
                  <thead className="bg-subtle text-left text-xs font-medium text-slate-600">
                    <tr>
                      <th scope="col" className="px-4 py-3">Date (UTC)</th>
                      <th scope="col" className="px-4 py-3">Type</th>
                      <th scope="col" className="px-4 py-3">Description</th>
                      <th scope="col" className="px-4 py-3 text-right">Delta (min)</th>
                      <th scope="col" className="px-4 py-3 text-right">Balance After</th>
                      <th scope="col" className="px-4 py-3">Idempotency Ref</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {ledger.items.map((item) => (
                      <tr key={item.id}>
                        <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-slate-600">
                          {item.created_at.replace("T", " ").slice(0, 19)}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-slate-800">
                          {item.tx_type}
                        </td>
                        <td className="px-4 py-3 text-slate-700">{item.description}</td>
                        <td className="whitespace-nowrap px-4 py-3 text-right font-semibold tabular-nums text-emerald-700">
                          {item.delta_minutes >= 0 ? `+${item.delta_minutes}` : item.delta_minutes}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums text-obsidian">
                          {item.balance_after_minutes} min
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-slate-500">
                          {item.idempotency_key.slice(0, 22)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
      ) : null}
    </AppShell>
  );
}
