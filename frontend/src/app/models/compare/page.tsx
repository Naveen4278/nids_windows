"use client";

import React, { useState, useEffect } from "react";
import {
  Scale,
  CheckCircle2,
  Trophy,
  Zap,
  AlertTriangle,
  RefreshCw,
  ShieldAlert,
  ArrowRight,
  ShieldCheck,
  Check,
  Cpu,
} from "lucide-react";
import { Card, CardHeader } from "@/components/ui/Card";
import { Table, TableHeader, TableRow, TableHead, TableCell } from "@/components/ui/Table";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Notification";
import { BarChart, BarDatum } from "@/components/ui/Charts";
import {
  compareModels,
  fetchSelectionPolicies,
  activateSelectedModel,
  ModelComparisonResponse,
  ModelRankingCandidate,
  SelectionPolicyDefinition,
} from "@/lib/api";

export default function ModelComparisonPage() {
  const [policies, setPolicies] = useState<Record<string, SelectionPolicyDefinition>>({});
  const [selectedPolicy, setSelectedPolicy] = useState<string>("balanced");
  const [comparisonData, setComparisonData] = useState<ModelComparisonResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [activatingId, setActivatingId] = useState<string | null>(null);
  const [alert, setAlert] = useState<{ type: "success" | "warning" | "danger"; message: string } | null>(null);

  const loadData = async (policyKey: string) => {
    setLoading(true);
    try {
      const [policiesRes, compRes] = await Promise.all([
        fetchSelectionPolicies(),
        compareModels({ policy: policyKey }),
      ]);
      setPolicies(policiesRes);
      setComparisonData(compRes);
    } catch (err: any) {
      setAlert({
        type: "danger",
        message: err.message || "Failed to load model comparison data",
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData(selectedPolicy);
  }, [selectedPolicy]);

  const handlePromote = async (candidate: ModelRankingCandidate) => {
    setActivatingId(candidate.version_id);
    try {
      await activateSelectedModel({
        model_version_id: candidate.version_id,
        environment: "production",
        policy: selectedPolicy,
        reason: `Promoted from Model Comparison under ${selectedPolicy} policy (Score: ${candidate.score.toFixed(1)})`,
      });
      setAlert({
        type: "success",
        message: `Successfully promoted ${candidate.model_name} (${candidate.version_string}) as primary active detector.`,
      });
      await loadData(selectedPolicy);
    } catch (err: any) {
      setAlert({
        type: "danger",
        message: err.message || "Failed to activate model.",
      });
    } finally {
      setActivatingId(null);
    }
  };

  const topModel = comparisonData?.top_selected_model;
  const eligibleModels = comparisonData?.rankings.filter((m) => m.is_eligible) || [];

  const latencyChartData: BarDatum[] = eligibleModels.slice(0, 6).map((m) => ({
    label: (m.model_name || "Model").length > 15 ? (m.model_name || "Model").slice(0, 14) + "…" : (m.model_name || "Model"),
    value: parseFloat((m.latency_ms ?? 0).toFixed(3)),
    color: m.version_id === topModel?.version_id ? "#2563EB" : "#64748B",
  }));

  const scoreChartData: BarDatum[] = eligibleModels.slice(0, 6).map((m) => ({
    label: (m.model_name || "Model").length > 15 ? (m.model_name || "Model").slice(0, 14) + "…" : (m.model_name || "Model"),
    value: parseFloat((m.score ?? 0).toFixed(1)),
    color: m.version_id === topModel?.version_id ? "#16A34A" : "#2563EB",
  }));

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-[#111827] tracking-tight">Cross-Model Architecture Comparison</h2>
          <p className="text-xs text-[#64748B] mt-0.5">
            Empirical benchmark of detection accuracy, minority attack recall, validation score, and line-rate latency across classical ML & PyTorch architectures.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => loadData(selectedPolicy)}
            disabled={loading}
            className="flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh Benchmark</span>
          </Button>
        </div>
      </div>

      {alert && (
        <Alert
          type={alert.type}
          title={alert.type === "success" ? "Operation Successful" : "Notification"}
          onClose={() => setAlert(null)}
        >
          {alert.message}
        </Alert>
      )}

      
      <Card className="bg-[#FFFFFF]">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <span className="text-xs font-semibold text-[#111827] block">Selection Evaluation Policy</span>
            <span className="text-[11px] text-[#64748B]">
              Weights penalize overfitting and prioritize high minority-class recall over simple accuracy alone.
            </span>
          </div>
          <div className="inline-flex rounded-md border border-[#E5E7EB] bg-[#F8FAFC] p-0.5">
            {Object.keys(policies).length > 0 ? (
              Object.entries(policies).map(([key, p]) => (
                <button
                  key={key}
                  onClick={() => setSelectedPolicy(key)}
                  className={`px-3 py-1 text-xs font-medium rounded transition-all capitalize ${
                    selectedPolicy === key
                      ? "bg-[#FFFFFF] text-[#2563EB] shadow-sm font-semibold"
                      : "text-[#64748B] hover:text-[#111827]"
                  }`}
                >
                  {key.replace("_", " ")}
                </button>
              ))
            ) : (
              ["balanced", "high_recall", "low_latency"].map((key) => (
                <button
                  key={key}
                  onClick={() => setSelectedPolicy(key)}
                  className={`px-3 py-1 text-xs font-medium rounded transition-all capitalize ${
                    selectedPolicy === key
                      ? "bg-[#FFFFFF] text-[#2563EB] shadow-sm font-semibold"
                      : "text-[#64748B] hover:text-[#111827]"
                  }`}
                >
                  {key.replace("_", " ")}
                </button>
              ))
            )}
          </div>
        </div>

        
        {comparisonData?.policy_weights && (
          <div className="mt-4 pt-3 border-t border-[#F1F5F9] flex flex-wrap items-center gap-4 text-xs font-mono">
            <span className="text-[10px] text-[#64748B] font-sans font-medium uppercase tracking-wider">
              Active Criteria Weights:
            </span>
            {Object.entries(comparisonData.policy_weights).map(([k, w]) => (
              <span key={k} className="inline-flex items-center gap-1 text-[#111827] bg-[#F8FAFC] px-2 py-0.5 rounded border border-[#E5E7EB]">
                <span className="text-[#64748B]">{k.replace("_", " ")}:</span>
                <span className="font-semibold text-[#2563EB]">{(w * 100).toFixed(0)}%</span>
              </span>
            ))}
          </div>
        )}
      </Card>

      
      {topModel ? (
        <Card className="border-[#2563EB]/40 bg-[#FFFFFF]">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
            <div className="flex items-start gap-4">
              <div className="w-12 h-12 rounded-lg bg-[#EFF6FF] border border-[#BFDBFE] flex items-center justify-center text-[#2563EB] shrink-0 mt-0.5">
                <Trophy className="w-6 h-6" />
              </div>
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="text-base font-bold text-[#111827]">{topModel.model_name}</h3>
                  <Badge variant="active">Rank #1 Best Fit</Badge>
                  {topModel.is_current_active && (
                    <Badge variant="normal" className="flex items-center gap-1">
                      <CheckCircle2 className="w-3 h-3" />
                      <span>Current Active Detector</span>
                    </Badge>
                  )}
                  <Badge variant="info">{topModel.architecture}</Badge>
                </div>
                <p className="text-xs text-[#64748B] max-w-2xl leading-relaxed">
                  {typeof topModel.explanation === "object" ? topModel.explanation?.summary : topModel.explanation || "No explanation summary available."}
                </p>
                {typeof topModel.explanation === "object" && Array.isArray(topModel.explanation?.pros) && topModel.explanation.pros.length > 0 && (
                  <div className="flex flex-wrap items-center gap-2 pt-1 text-[11px]">
                    {topModel.explanation.pros.map((pro, i) => (
                      <span key={i} className="inline-flex items-center gap-1 text-[#16A34A] bg-[#F0FDF4] px-2 py-0.5 rounded border border-[#BBF7D0]">
                        <Check className="w-3 h-3" />
                        {pro}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-6 lg:border-l lg:border-[#E5E7EB] lg:pl-6">
              <div className="grid grid-cols-3 gap-4 text-xs font-mono">
                <div>
                  <span className="text-[10px] text-[#64748B] block font-sans">SUITABILITY SCORE</span>
                  <span className="text-base font-bold text-[#16A34A]">{topModel.score.toFixed(1)}/100</span>
                </div>
                <div>
                  <span className="text-[10px] text-[#64748B] block font-sans">MACRO F1</span>
                  <span className="text-base font-bold text-[#2563EB]">{(topModel.macro_f1 * 100).toFixed(1)}%</span>
                </div>
                <div>
                  <span className="text-[10px] text-[#64748B] block font-sans">INFERENCE LATENCY</span>
                  <span className="text-base font-bold text-[#111827]">{topModel.latency_ms.toFixed(2)} ms</span>
                </div>
              </div>

              {!topModel.is_current_active && (
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => handlePromote(topModel)}
                  disabled={activatingId === topModel.version_id}
                  className="whitespace-nowrap flex items-center gap-1.5"
                >
                  <ShieldCheck className="w-4 h-4" />
                  <span>{activatingId === topModel.version_id ? "Activating..." : "Promote to Production"}</span>
                </Button>
              )}
            </div>
          </div>
        </Card>
      ) : null}

      
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card>
          <CardHeader
            title="Inference Latency Benchmark (ms)"
            subtitle="Lower is better — Line-rate target < 5.0 ms per flow"
          />
          {latencyChartData.length > 0 ? (
            <div className="pt-2">
              <BarChart data={latencyChartData} height={160} valueSuffix=" ms" />
            </div>
          ) : (
            <div className="h-40 flex items-center justify-center text-xs text-[#94A3B8]">
              No latency benchmark data available
            </div>
          )}
        </Card>

        <Card>
          <CardHeader
            title="Composite Suitability Score (0-100)"
            subtitle="Multi-criteria weighted rating under current policy"
          />
          {scoreChartData.length > 0 ? (
            <div className="pt-2">
              <BarChart data={scoreChartData} height={160} valueSuffix=" pts" />
            </div>
          ) : (
            <div className="h-40 flex items-center justify-center text-xs text-[#94A3B8]">
              No evaluation data available
            </div>
          )}
        </Card>
      </div>

      
      <Card>
        <CardHeader
          title="Comparative Evaluation Matrix"
          subtitle={`Evaluated ${comparisonData?.total_models_evaluated || 0} registered models (${comparisonData?.eligible_models_count || 0} verified eligible)`}
        />
        <div className="overflow-x-auto">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Rank & Model Name</TableHead>
                <TableHead>Architecture</TableHead>
                <TableHead>Macro F1</TableHead>
                <TableHead>Minority Recall</TableHead>
                <TableHead>Validation Perf</TableHead>
                <TableHead>Latency</TableHead>
                <TableHead>Compactness</TableHead>
                <TableHead>Composite Score</TableHead>
                <TableHead>Status & Action</TableHead>
              </TableRow>
            </TableHeader>
            <tbody>
              {comparisonData?.rankings && comparisonData.rankings.length > 0 ? (
                comparisonData.rankings.map((candidate, idx) => (
                  <TableRow key={candidate.version_id} className={candidate.is_current_active ? "bg-[#EFF6FF]/20" : ""}>
                    <TableCell>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-mono font-bold text-[#64748B] w-5">
                          #{idx + 1}
                        </span>
                        <div>
                          <div className="font-semibold text-xs text-[#111827] flex items-center gap-1.5">
                            {candidate.model_name}
                            {candidate.is_current_active && (
                              <Badge variant="active" className="text-[10px] py-0 px-1">ACTIVE</Badge>
                            )}
                          </div>
                          <span className="text-[11px] text-[#64748B] font-mono">
                            {candidate.version_string} • {candidate.framework}
                          </span>
                        </div>
                      </div>
                    </TableCell>
                    <TableCell>
                      <span className="text-xs text-[#111827]">{candidate.architecture}</span>
                    </TableCell>
                    <TableCell className="font-mono text-xs font-semibold text-[#111827]">
                      {(candidate.macro_f1 * 100).toFixed(1)}%
                    </TableCell>
                    <TableCell className="font-mono text-xs font-semibold text-[#2563EB]">
                      {(candidate.minority_recall * 100).toFixed(1)}%
                    </TableCell>
                    <TableCell className="font-mono text-xs text-[#64748B]">
                      {(candidate.validation_performance * 100).toFixed(1)}%
                    </TableCell>
                    <TableCell className="font-mono text-xs text-[#111827]">
                      {candidate.latency_ms.toFixed(3)} ms
                    </TableCell>
                    <TableCell className="font-mono text-xs text-[#64748B]">
                      {candidate.file_size_mb.toFixed(2)} MB
                    </TableCell>
                    <TableCell>
                      {candidate.is_eligible ? (
                        <div className="flex items-center gap-1.5 font-mono text-xs">
                          <span className="font-bold text-[#16A34A]">{candidate.score.toFixed(1)}</span>
                          <span className="text-[#94A3B8]">/100</span>
                        </div>
                      ) : (
                        <Badge variant="failed">Ineligible</Badge>
                      )}
                    </TableCell>
                    <TableCell>
                      <div className="flex items-center gap-2">
                        {candidate.is_current_active ? (
                          <span className="text-xs text-[#16A34A] font-medium flex items-center gap-1">
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            Production
                          </span>
                        ) : candidate.is_eligible ? (
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => handlePromote(candidate)}
                            disabled={activatingId === candidate.version_id}
                            className="text-xs h-7 px-2.5"
                          >
                            {activatingId === candidate.version_id ? "Activating..." : "Promote"}
                          </Button>
                        ) : (
                          <span className="text-[11px] text-[#DC2626]" title={candidate.rejection_reason || "Validation failed"}>
                            Failed Gate
                          </span>
                        )}
                      </div>
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                <TableRow>
                  <TableCell colSpan={9} className="text-center py-8 text-xs text-[#94A3B8]">
                    {loading ? "Evaluating models..." : "No models found to compare. Train models via Classical ML or Deep Learning pages."}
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
