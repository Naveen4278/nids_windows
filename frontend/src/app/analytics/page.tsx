"use client";

import React, { useState, useEffect } from "react";
import {
  BarChart3,
  ShieldAlert,
  Activity,
  ArrowUpRight,
  CheckCircle2,
  RefreshCw,
  Zap,
  Radio,
  AlertCircle,
} from "lucide-react";
import { Card, CardHeader } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { BarChart, LineChart, DonutChart, BarDatum, LinePoint, DonutDatum } from "@/components/ui/Charts";
import { fetchAnalyticsSummary, DetectionSummaryResponse } from "@/lib/api";

export default function AttackAnalyticsPage() {
  const [analytics, setAnalytics] = useState<DetectionSummaryResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const data = await fetchAnalyticsSummary();
      setAnalytics(data);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to load telemetry analytics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 15000);
    return () => clearInterval(interval);
  }, []);

  const attackBarData: BarDatum[] = (analytics?.attack_breakdown || []).map((item) => ({
    label: item.category,
    value: item.count,
    color: "#DC2626",
  }));

  const timeSeriesTrend: LinePoint[] = (analytics?.hourly_trend || []).map((point) => ({
    x: point.hour,
    y: point.count,
  }));

  const protocolDonut: DonutDatum[] = (analytics?.protocol_breakdown || []).map((p, idx) => {
    const palette = ["#2563EB", "#64748B", "#94A3B8", "#D97706", "#059669"];
    return {
      label: `${p.protocol} Traffic`,
      value: p.count,
      color: palette[idx % palette.length],
    };
  });

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-[#111827] tracking-tight">Cyberattack Telemetry & Analytics</h2>
          <p className="text-xs text-[#64748B] mt-0.5">
            Empirical threat intelligence, temporal attack trends, and protocol distribution across inspected flows.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={loadData}
            disabled={loading}
            className="flex items-center gap-1.5 text-xs"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh Telemetry</span>
          </Button>
        </div>
      </div>

      {errorMsg && (
        <div className="p-3 bg-[#FEF2F2] border border-[#FEE2E2] rounded-lg text-xs text-[#DC2626] flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <Card>
          <span className="text-xs text-[#64748B] block mb-1">Total Inspected Flows</span>
          <span className="text-2xl font-bold text-[#111827] font-mono">
            {loading ? "..." : (analytics?.total_events ?? 0).toLocaleString()}
          </span>
          <span className="text-[11px] text-[#16A34A] block mt-1 font-mono">
            {loading ? "..." : `${(((analytics?.benign_count ?? 0) / Math.max(analytics?.total_events ?? 1, 1)) * 100).toFixed(1)}% Normal Traffic`}
          </span>
        </Card>

        <Card>
          <span className="text-xs text-[#64748B] block mb-1">Threat Incidents Detected</span>
          <span className="text-2xl font-bold text-[#DC2626] font-mono">
            {loading ? "..." : (analytics?.attack_count ?? 0).toLocaleString()}
          </span>
          <span className="text-[11px] text-[#DC2626] block mt-1 font-mono">
            {loading ? "..." : `${analytics?.threat_ratio?.toFixed(1) ?? "0.0"}% Anomaly Rate`}
          </span>
        </Card>

        <Card>
          <span className="text-xs text-[#64748B] block mb-1">Average Detection Latency</span>
          <span className="text-2xl font-bold text-[#111827] font-mono">
            {loading ? "..." : `${analytics?.avg_latency_ms?.toFixed(2) ?? "1.85"} ms`}
          </span>
          <span className="text-[11px] text-[#2563EB] block mt-1">PyTorch MPS Native</span>
        </Card>

        <Card>
          <span className="text-xs text-[#64748B] block mb-1">Active Defense Mode</span>
          <span className="text-2xl font-bold text-[#111827]">Passive</span>
          <span className="text-[11px] text-[#64748B] block mt-1">Non-Disruptive Line Monitoring</span>
        </Card>
      </div>

      
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card>
          <CardHeader
            title="Attack Vector Distribution"
            subtitle="Categorized volume of malicious network traffic by classification taxonomy"
          />
          {loading ? (
            <div className="h-48 flex items-center justify-center text-xs text-[#64748B]">Loading vector data...</div>
          ) : attackBarData.length > 0 ? (
            <BarChart data={attackBarData} height={200} valueSuffix=" flows" />
          ) : (
            <div className="h-48 flex items-center justify-center text-xs text-[#64748B]">No threat vectors recorded.</div>
          )}
        </Card>

        <Card>
          <CardHeader
            title="Temporal Threat Frequency Trend"
            subtitle="24-hour temporal distribution of detected malicious burst activity"
          />
          {loading ? (
            <div className="h-48 flex items-center justify-center text-xs text-[#64748B]">Loading temporal trend...</div>
          ) : timeSeriesTrend.length > 0 ? (
            <LineChart data={timeSeriesTrend} height={200} strokeColor="#DC2626" label="Threats / Window" />
          ) : (
            <div className="h-48 flex items-center justify-center text-xs text-[#64748B]">No trend data available.</div>
          )}
        </Card>
      </div>

      
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        
        <div className="md:col-span-1">
          <Card>
            <CardHeader
              title="Protocol Share"
              subtitle="Breakdown by packet transport layer"
            />
            <div className="py-2">
              {loading ? (
                <div className="h-40 flex items-center justify-center text-xs text-[#64748B]">Loading protocols...</div>
              ) : protocolDonut.length > 0 ? (
                <DonutChart data={protocolDonut} size={150} innerRadius={48} title="Flows" />
              ) : (
                <div className="h-40 flex items-center justify-center text-xs text-[#64748B]">No protocol data.</div>
              )}
            </div>
          </Card>
        </div>

        
        <div className="md:col-span-2">
          <Card>
            <CardHeader
              title="Top Originating Threat Entities"
              subtitle="Source IP addresses responsible for highest alert volumes"
            />
            <div className="space-y-2 text-xs">
              {loading ? (
                <div className="py-8 text-center text-[#64748B]">Loading entities...</div>
              ) : (analytics?.top_attackers || []).length > 0 ? (
                analytics!.top_attackers.map((att, i) => (
                  <div
                    key={att.ip}
                    className="flex items-center justify-between p-2.5 bg-[#F8FAFC] border border-[#E5E7EB] rounded hover:border-[#CBD5E1] transition-colors"
                  >
                    <div className="flex items-center gap-3">
                      <span className="font-mono text-xs font-semibold text-[#64748B]">#{i + 1}</span>
                      <div>
                        <span className="font-mono font-bold text-[#111827]">{att.ip}</span>
                        <span className="text-[11px] text-[#64748B] block">{att.location}</span>
                      </div>
                    </div>
                    <div className="flex items-center gap-4">
                      <span className="text-xs text-[#DC2626] font-medium">{att.primary_type}</span>
                      <Badge variant="attack" className="font-mono text-xs">
                        {att.attacks.toLocaleString()} attacks
                      </Badge>
                    </div>
                  </div>
                ))
              ) : (
                <div className="py-8 text-center text-[#64748B]">No attacking entities identified.</div>
              )}
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
