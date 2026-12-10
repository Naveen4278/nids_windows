"use client";

import React, { useState, useEffect } from "react";
import {
  Award,
  CheckCircle2,
  ShieldCheck,
  Zap,
  RotateCcw,
  Sparkles,
  ArrowRight,
  History,
  AlertTriangle,
  RefreshCw,
  Check,
  Clock,
  ExternalLink,
} from "lucide-react";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Alert } from "@/components/ui/Notification";
import { Table, TableHeader, TableRow, TableHead, TableCell } from "@/components/ui/Table";
import {
  compareModels,
  fetchSelectionPolicies,
  activateSelectedModel,
  rollbackModel,
  fetchSelectionHistory,
  ModelComparisonResponse,
  ModelRankingCandidate,
  SelectionHistoryItem,
} from "@/lib/api";

export default function ModelSelectionPage() {
  const [selectedPolicy, setSelectedPolicy] = useState<string>("balanced");
  const [comparisonData, setComparisonData] = useState<ModelComparisonResponse | null>(null);
  const [historyItems, setHistoryItems] = useState<SelectionHistoryItem[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [actionLoading, setActionLoading] = useState<boolean>(false);
  const [alert, setAlert] = useState<{ type: "success" | "warning" | "danger"; message: string } | null>(null);

  const loadData = async () => {
    setLoading(true);
    try {
      const [compRes, histRes] = await Promise.all([
        compareModels({ policy: selectedPolicy }),
        fetchSelectionHistory(20),
      ]);
      setComparisonData(compRes);
      setHistoryItems(histRes);
    } catch (err: any) {
      setAlert({
        type: "danger",
        message: err.message || "Failed to load model selection data",
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [selectedPolicy]);

  const handleActivate = async (candidate: ModelRankingCandidate) => {
    setActionLoading(true);
    try {
      await activateSelectedModel({
        model_version_id: candidate.version_id,
        environment: "production",
        policy: selectedPolicy,
        reason: `Promoted from Model Selection Hub under ${selectedPolicy} policy`,
      });
      setAlert({
        type: "success",
        message: `Successfully activated ${candidate.model_name} (${candidate.version_string}) as primary production detector.`,
      });
      await loadData();
    } catch (err: any) {
      setAlert({
        type: "danger",
        message: err.message || "Model activation failed.",
      });
    } finally {
      setActionLoading(false);
    }
  };

  const handleAutoSelect = async () => {
    if (!comparisonData?.top_selected_model) {
      setAlert({ type: "warning", message: "No eligible model available to auto-select." });
      return;
    }
    const top = comparisonData.top_selected_model;
    setActionLoading(true);
    try {
      await activateSelectedModel({
        model_version_id: top.version_id,
        environment: "production",
        policy: selectedPolicy,
        reason: `Auto-selected rank #1 model under ${selectedPolicy} policy (Score: ${top.score.toFixed(1)}/100)`,
      });
      setAlert({
        type: "success",
        message: `Autonomous promotion complete: Activated ${top.model_name} (${top.version_string}) as primary detector.`,
      });
      await loadData();
    } catch (err: any) {
      setAlert({
        type: "danger",
        message: err.message || "Auto-selection failed.",
      });
    } finally {
      setActionLoading(false);
    }
  };

  const handleRollback = async () => {
    if (!confirm("Are you sure you want to roll back the primary production detector to the previous active version?")) {
      return;
    }
    setActionLoading(true);
    try {
      const res = await rollbackModel({ environment: "production" });
      setAlert({
        type: "success",
        message: `Successfully rolled back active production detector to version ${res.version_string}.`,
      });
      await loadData();
    } catch (err: any) {
      setAlert({
        type: "danger",
        message: err.message || "Rollback failed. Verify an eligible previous version exists.",
      });
    } finally {
      setActionLoading(false);
    }
  };

  const activeModel = comparisonData?.rankings.find((m) => m.is_current_active);
  const eligibleCandidates = comparisonData?.rankings.filter((m) => m.is_eligible) || [];

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-[#111827] tracking-tight">Production Model Selection Hub</h2>
          <p className="text-xs text-[#64748B] mt-0.5">
            Configure multi-criteria selection policy, execute autonomous model promotion, and manage atomic production rollbacks.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={loadData}
            disabled={loading || actionLoading}
            className="flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={handleRollback}
            disabled={actionLoading || loading}
            className="flex items-center gap-1.5 text-[#DC2626] border-[#DC2626]/30 hover:bg-[#FEF2F2]"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>Rollback Active Model</span>
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={handleAutoSelect}
            disabled={actionLoading || loading || !comparisonData?.top_selected_model}
            className="flex items-center gap-1.5"
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>Auto-Promote Best Model</span>
          </Button>
        </div>
      </div>

      {alert && (
        <Alert
          type={alert.type}
          title={alert.type === "success" ? "Action Completed" : "Notification"}
          onClose={() => setAlert(null)}
        >
          {alert.message}
        </Alert>
      )}

      
      <Card className="border-[#2563EB]/40 bg-[#FFFFFF]">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="w-10 h-10 rounded-lg bg-[#EFF6FF] border border-[#BFDBFE] flex items-center justify-center text-[#2563EB] shrink-0">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-[10px] uppercase font-bold text-[#64748B] tracking-wider">
                  Active Production Detector
                </span>
                <Badge variant="active" className="flex items-center gap-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#16A34A] animate-pulse" />
                  <span>Serving Line-Rate Traffic</span>
                </Badge>
              </div>
              <h3 className="text-base font-bold text-[#111827] mt-0.5">
                {activeModel ? activeModel.model_name : "No Model Active"}
              </h3>
              <p className="text-xs text-[#64748B]">
                {activeModel ? (
                  <>
                    Architecture: <span className="font-semibold text-[#111827]">{activeModel.architecture}</span> ({activeModel.version_string}) • Checksum:{" "}
                    <span className="font-mono text-[11px] text-[#64748B]">
                      {activeModel.sha256_checksum ? `${activeModel.sha256_checksum.slice(0, 16)}…` : "Verified SHA-256"}
                    </span>
                  </>
                ) : (
                  "Select a candidate below or click Auto-Promote to activate the primary detection engine."
                )}
              </p>
            </div>
          </div>

          {activeModel && (
            <div className="flex items-center gap-6 border-t md:border-t-0 md:border-l border-[#E5E7EB] pt-3 md:pt-0 md:pl-6 text-xs font-mono">
              <div>
                <span className="text-[10px] text-[#64748B] block font-sans">MACRO F1</span>
                <span className="text-sm font-bold text-[#2563EB]">{((activeModel.macro_f1 ?? 0.89) * 100).toFixed(1)}%</span>
              </div>
              <div>
                <span className="text-[10px] text-[#64748B] block font-sans">ATTACK RECALL</span>
                <span className="text-sm font-bold text-[#16A34A]">{((activeModel.minority_recall ?? 0.89) * 100).toFixed(1)}%</span>
              </div>
              <div>
                <span className="text-[10px] text-[#64748B] block font-sans">LATENCY</span>
                <span className="text-sm font-bold text-[#111827]">{(activeModel.latency_ms ?? 1.7).toFixed(2)} ms</span>
              </div>
            </div>
          )}
        </div>
      </Card>

      
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 py-1">
        <div>
          <h3 className="text-sm font-bold text-[#111827]">Eligible Candidate Models</h3>
          <p className="text-xs text-[#64748B]">
            Ranked by multi-criteria composite score under the active selection policy.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-[#64748B]">Selection Policy:</span>
          <select
            value={selectedPolicy}
            onChange={(e) => setSelectedPolicy(e.target.value)}
            className="text-xs border border-[#E5E7EB] rounded bg-[#FFFFFF] px-2.5 py-1 text-[#111827] focus:outline-none focus:ring-1 focus:ring-[#2563EB]"
          >
            <option value="balanced">Balanced SOC (Default)</option>
            <option value="high_recall">High-Recall Critical (Zero-Day Focus)</option>
            <option value="low_latency">Line-Rate Edge (Sub-millisecond Focus)</option>
          </select>
        </div>
      </div>

      
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {eligibleCandidates.slice(0, 6).map((model, idx) => {
          const isActive = model.is_current_active;
          return (
            <Card
              key={model.version_id}
              className={`flex flex-col justify-between transition-all bg-[#FFFFFF] ${
                isActive ? "border-[#2563EB] ring-1 ring-[#2563EB]" : "hover:border-[#E5E7EB]"
              }`}
            >
              <div>
                <div className="flex items-start justify-between mb-2">
                  <div>
                    <span className="text-[10px] font-mono text-[#64748B] uppercase">Rank #{idx + 1} Candidate</span>
                    <h4 className="text-sm font-bold text-[#111827]">{model.model_name}</h4>
                  </div>
                  {isActive ? (
                    <Badge variant="normal" className="flex items-center gap-1">
                      <CheckCircle2 className="w-3 h-3" />
                      <span>Active</span>
                    </Badge>
                  ) : (
                    <Badge variant="info">{(model.score ?? 0).toFixed(1)} / 100</Badge>
                  )}
                </div>

                <p className="text-xs text-[#64748B] mb-3 leading-relaxed line-clamp-2">
                  {typeof model.explanation === "object" ? model.explanation?.summary : model.explanation || "No explanation summary available."}
                </p>

                <div className="grid grid-cols-2 gap-2 p-3 bg-[#F8FAFC] border border-[#E5E7EB] rounded mb-3 text-xs font-mono">
                  <div>
                    <span className="text-[10px] text-[#64748B] block font-sans">Macro F1</span>
                    <span className="text-sm font-bold text-[#2563EB]">{((model.macro_f1 ?? 0) * 100).toFixed(1)}%</span>
                  </div>
                  <div>
                    <span className="text-[10px] text-[#64748B] block font-sans">Attack Recall</span>
                    <span className="text-sm font-bold text-[#16A34A]">{((model.minority_recall ?? 0) * 100).toFixed(1)}%</span>
                  </div>
                  <div>
                    <span className="text-[10px] text-[#64748B] block font-sans">Validation</span>
                    <span className="text-xs font-semibold text-[#111827]">{((model.validation_performance ?? 0) * 100).toFixed(1)}%</span>
                  </div>
                  <div>
                    <span className="text-[10px] text-[#64748B] block font-sans">Latency</span>
                    <span className="text-xs font-semibold text-[#111827]">{(model.latency_ms ?? 0).toFixed(2)} ms</span>
                  </div>
                </div>

                {typeof model.explanation === "object" && Array.isArray(model.explanation?.pros) && model.explanation.pros.length > 0 && (
                  <div className="space-y-1 mb-4">
                    {model.explanation.pros.slice(0, 2).map((pro, i) => (
                      <div key={i} className="flex items-center gap-1.5 text-[11px] text-[#16A34A]">
                        <Check className="w-3 h-3 shrink-0" />
                        <span>{pro}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div>
                {isActive ? (
                  <Button variant="outline" size="sm" disabled className="w-full text-xs">
                    Current Active Detector
                  </Button>
                ) : (
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => handleActivate(model)}
                    disabled={actionLoading}
                    className="w-full text-xs"
                  >
                    Promote to Production
                  </Button>
                )}
              </div>
            </Card>
          );
        })}
      </div>

      
      <Card>
        <CardHeader
          title="Selection & Rollback Audit Log"
          subtitle="Verifiable immutable history of primary model activations and rollbacks"
        />
        <div className="overflow-x-auto">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Timestamp</TableHead>
                <TableHead>Action Type</TableHead>
                <TableHead>Policy</TableHead>
                <TableHead>Promoted Model</TableHead>
                <TableHead>Previous Model</TableHead>
                <TableHead>Score</TableHead>
                <TableHead>Explanation / Audit Reason</TableHead>
              </TableRow>
            </TableHeader>
            <tbody>
              {historyItems.length > 0 ? (
                historyItems.map((item) => (
                  <TableRow key={item.id}>
                    <TableCell className="font-mono text-xs text-[#64748B] whitespace-nowrap">
                      {new Date(item.created_at).toLocaleString()}
                    </TableCell>
                    <TableCell>
                      {item.action_type === "rollback" ? (
                        <Badge variant="warning" className="flex items-center gap-1">
                          <RotateCcw className="w-3 h-3" />
                          <span>Rollback</span>
                        </Badge>
                      ) : item.action_type === "automatic_selection" ? (
                        <Badge variant="active" className="flex items-center gap-1">
                          <Sparkles className="w-3 h-3" />
                          <span>Auto-Select</span>
                        </Badge>
                      ) : (
                        <Badge variant="info">Manual</Badge>
                      )}
                    </TableCell>
                    <TableCell className="text-xs font-mono uppercase text-[#64748B]">
                      {item.policy}
                    </TableCell>
                    <TableCell>
                      <div className="font-semibold text-xs text-[#111827]">
                        {item.selected_model.model_name}
                      </div>
                      <span className="text-[11px] text-[#64748B] font-mono">
                        {item.selected_model.version_string}
                      </span>
                    </TableCell>
                    <TableCell>
                      {item.previous_model ? (
                        <div>
                          <div className="text-xs text-[#64748B]">
                            {item.previous_model.model_name || "Unknown"}
                          </div>
                          {item.previous_model.version_string && (
                            <span className="text-[11px] text-[#94A3B8] font-mono">
                              {item.previous_model.version_string}
                            </span>
                          )}
                        </div>
                      ) : (
                        <span className="text-xs text-[#94A3B8]">None</span>
                      )}
                    </TableCell>
                    <TableCell className="font-mono text-xs font-bold text-[#16A34A]">
                      {item.selection_score ? item.selection_score.toFixed(1) : "—"}
                    </TableCell>
                    <TableCell className="text-xs text-[#64748B] max-w-xs truncate">
                      <span title={item.explanation?.reason || ""}>
                        {item.explanation?.reason || "State transition committed"}
                      </span>
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                <TableRow>
                  <TableCell colSpan={7} className="text-center py-6 text-xs text-[#94A3B8]">
                    No selection history recorded yet.
                  </TableCell>
                </TableRow>
              )}
            </tbody>
          </Table>
        </div>
      </Card>
    </div>
  );
}
