"use client";

import React, { useState, useEffect } from "react";
import {
  Lightbulb,
  CheckCircle2,
  ShieldAlert,
  ArrowRight,
  RefreshCw,
  Cpu,
  Layers,
  History,
  Activity,
  Sliders,
  Sparkles,
} from "lucide-react";
import { Card, CardHeader } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Table, TableHeader, TableRow, TableHead, TableCell } from "@/components/ui/Table";
import {
  fetchGlobalImportance,
  fetchLocalExplanation,
  fetchExplanationHistory,
  GlobalImportanceResponse,
  LocalExplanationResponse,
  ExplanationHistoryItem,
} from "@/lib/api";

const PRESET_FLOWS = [
  {
    name: "Metasploit Exploit (Port 4444)",
    features: {
      destination_port: 4444,
      source_port: 51234,
      flow_duration: 0.05,
      packet_length: 1400,
      byte_rate: 85000.0,
      tcp_flags_syn: 1,
      tcp_flags_ack: 0,
    },
  },
  {
    name: "SYN Flood DoS Attack",
    features: {
      destination_port: 80,
      source_port: 49152,
      flow_duration: 0.001,
      packet_length: 64,
      byte_rate: 450000.0,
      tcp_flags_syn: 1,
      tcp_flags_ack: 0,
    },
  },
  {
    name: "Standard HTTPS Web Session",
    features: {
      destination_port: 443,
      source_port: 54100,
      flow_duration: 12.5,
      packet_length: 512,
      byte_rate: 1200.0,
      tcp_flags_syn: 0,
      tcp_flags_ack: 1,
    },
  },
  {
    name: "Internal DNS Query",
    features: {
      destination_port: 53,
      source_port: 61002,
      flow_duration: 0.02,
      packet_length: 128,
      byte_rate: 450.0,
      tcp_flags_syn: 0,
      tcp_flags_ack: 0,
    },
  },
];

export default function ExplainabilityPage() {
  const [activeTab, setActiveTab] = useState<"global" | "local" | "history">("global");

  const [globalData, setGlobalData] = useState<GlobalImportanceResponse | null>(null);
  const [globalLoading, setGlobalLoading] = useState(false);
  const [backgroundSamples, setBackgroundSamples] = useState(50);

  const [flowInputs, setFlowInputs] = useState<Record<string, any>>(PRESET_FLOWS[0].features);
  const [localData, setLocalData] = useState<LocalExplanationResponse | null>(null);
  const [localLoading, setLocalLoading] = useState(false);

  const [historyData, setHistoryData] = useState<ExplanationHistoryItem[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);

  const loadGlobalImportance = async (samples = backgroundSamples) => {
    setGlobalLoading(true);
    try {
      const data = await fetchGlobalImportance(undefined, samples);
      setGlobalData(data);
    } catch (err) {
      console.error("Global SHAP calculation failed:", err);
    } finally {
      setGlobalLoading(false);
    }
  };

  const handleExplainFlow = async () => {
    setLocalLoading(true);
    try {
      const data = await fetchLocalExplanation(flowInputs);
      setLocalData(data);
    } catch (err) {
      console.error("Local SHAP calculation failed:", err);
    } finally {
      setLocalLoading(false);
    }
  };

  const loadHistory = async () => {
    setHistoryLoading(true);
    try {
      const hist = await fetchExplanationHistory(20);
      setHistoryData(hist);
    } catch (err) {
      console.error("Failed to load history:", err);
    } finally {
      setHistoryLoading(false);
    }
  };

  useEffect(() => {
    loadGlobalImportance();
    handleExplainFlow();
    loadHistory();
  }, []);

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-[#111827] tracking-tight">Model Explainability & SHAP Interpretability</h2>
          <p className="text-xs text-[#64748B] mt-0.5">
            Empirical Shapley additive feature attributions derived directly from model estimators and network flows.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="normal" className="flex items-center gap-1 font-mono text-[11px]">
            <CheckCircle2 className="w-3 h-3 text-[#16A34A]" />
            <span>Mathematical Verifiability (No Fabrication)</span>
          </Badge>
        </div>
      </div>

      
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Card className="p-4">
          <div className="text-xs text-[#64748B] flex items-center gap-1.5">
            <Cpu className="w-3.5 h-3.5 text-[#2563EB]" />
            <span>Active Model</span>
          </div>
          <div className="text-sm font-bold text-[#111827] mt-1 font-mono">
            {globalData ? globalData.model_name : "Loading..."}
          </div>
          <div className="text-[11px] text-[#64748B] mt-0.5 font-mono">
            {globalData ? `${globalData.architecture} (${globalData.version_string})` : "Resolving active model"}
          </div>
        </Card>

        <Card className="p-4">
          <div className="text-xs text-[#64748B] flex items-center gap-1.5">
            <Layers className="w-3.5 h-3.5 text-[#2563EB]" />
            <span>Analyzed Features</span>
          </div>
          <div className="text-sm font-bold text-[#111827] mt-1 font-mono">
            {globalData ? `${globalData.total_features_analyzed} Dimensions` : "16 Dimensions"}
          </div>
          <div className="text-[11px] text-[#64748B] mt-0.5">Schema-aligned flow attributes</div>
        </Card>

        <Card className="p-4">
          <div className="text-xs text-[#64748B] flex items-center gap-1.5">
            <Sliders className="w-3.5 h-3.5 text-[#2563EB]" />
            <span>Baseline Value (E[f(x)])</span>
          </div>
          <div className="text-sm font-bold text-[#111827] mt-1 font-mono">
            {globalData ? globalData.baseline_value.toFixed(4) : "0.5000"}
          </div>
          <div className="text-[11px] text-[#64748B] mt-0.5">Prior background probability expectation</div>
        </Card>

        <Card className="p-4">
          <div className="text-xs text-[#64748B] flex items-center gap-1.5">
            <Activity className="w-3.5 h-3.5 text-[#2563EB]" />
            <span>Explainer Engine</span>
          </div>
          <div className="text-sm font-bold text-[#111827] mt-1 font-mono text-[#2563EB]">
            TreeExplainer / SHAP
          </div>
          <div className="text-[11px] text-[#64748B] mt-0.5">Game-theoretic feature attributions</div>
        </Card>
      </div>

      
      <div className="flex border-b border-[#E5E7EB] gap-2">
        <button
          onClick={() => setActiveTab("global")}
          className={`pb-3 px-4 text-xs font-semibold border-b-2 transition-colors flex items-center gap-2 ${
            activeTab === "global"
              ? "border-[#2563EB] text-[#2563EB]"
              : "border-transparent text-[#64748B] hover:text-[#111827]"
          }`}
        >
          <Lightbulb className="w-3.5 h-3.5" />
          <span>Global Feature Importance</span>
        </button>

        <button
          onClick={() => setActiveTab("local")}
          className={`pb-3 px-4 text-xs font-semibold border-b-2 transition-colors flex items-center gap-2 ${
            activeTab === "local"
              ? "border-[#2563EB] text-[#2563EB]"
              : "border-transparent text-[#64748B] hover:text-[#111827]"
          }`}
        >
          <Sparkles className="w-3.5 h-3.5" />
          <span>Local Prediction Inspector</span>
        </button>

        <button
          onClick={() => {
            setActiveTab("history");
            loadHistory();
          }}
          className={`pb-3 px-4 text-xs font-semibold border-b-2 transition-colors flex items-center gap-2 ${
            activeTab === "history"
              ? "border-[#2563EB] text-[#2563EB]"
              : "border-transparent text-[#64748B] hover:text-[#111827]"
          }`}
        >
          <History className="w-3.5 h-3.5" />
          <span>Explanation Run History</span>
        </button>
      </div>

      
      {activeTab === "global" && (
        <Card>
          <CardHeader
            title="Empirical Global Feature Importance (SHAP Summary)"
            subtitle="Derived from mean absolute Shapley values across representative background flow records"
            action={
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => loadGlobalImportance()}
                  disabled={globalLoading}
                  className="flex items-center gap-1.5 text-xs"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${globalLoading ? "animate-spin" : ""}`} />
                  <span>Re-compute SHAP</span>
                </Button>
              </div>
            }
          />
          <div className="p-6 space-y-4">
            {globalLoading ? (
              <div className="text-center py-12 text-xs text-[#64748B]">Computing SHAP game-theoretic attributions...</div>
            ) : globalData && globalData.global_feature_importance.length > 0 ? (
              <div className="space-y-3">
                {globalData.global_feature_importance.map((feat) => {
                  const pct = Math.max(feat.importance_score * 100, 1);
                  return (
                    <div key={feat.feature_name} className="space-y-1">
                      <div className="flex justify-between items-center text-xs">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-[11px] font-bold text-[#64748B] w-6">#{feat.rank}</span>
                          <span className="font-mono font-semibold text-[#111827]">{feat.feature_name}</span>
                        </div>
                        <div className="flex items-center gap-3">
                          <span className="text-[11px] text-[#64748B] font-mono">
                            |SHAP|: {feat.mean_abs_shap.toFixed(4)}
                          </span>
                          <span className="font-mono font-bold text-[#2563EB] w-12 text-right">{pct.toFixed(1)}%</span>
                        </div>
                      </div>
                      <div className="w-full bg-[#F1F5F9] rounded-full h-2 overflow-hidden border border-[#E5E7EB]">
                        <div
                          className="bg-[#2563EB] h-2 rounded-full transition-all duration-500"
                          style={{ width: `${Math.min(pct * 2.2, 100)}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="text-center py-12 text-xs text-[#64748B]">No global feature importances available.</div>
            )}
          </div>
        </Card>
      )}

      
      {activeTab === "local" && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          
          <Card className="lg:col-span-1 p-5 space-y-4">
            <div>
              <h3 className="text-sm font-bold text-[#111827]">Flow Sample Inspector</h3>
              <p className="text-xs text-[#64748B] mt-0.5">
                Select an attack archetype or modify raw flow parameters to calculate local feature attributions.
              </p>
            </div>

            <div className="space-y-2">
              <label className="text-xs font-semibold text-[#111827]">Archetype Presets</label>
              <div className="space-y-1.5">
                {PRESET_FLOWS.map((preset, idx) => (
                  <button
                    key={idx}
                    onClick={() => {
                      setFlowInputs(preset.features);
                    }}
                    className="w-full text-left p-2.5 rounded border border-[#E5E7EB] hover:bg-[#F8FAFC] text-xs transition-colors flex items-center justify-between"
                  >
                    <span className="font-medium text-[#111827]">{preset.name}</span>
                    <ArrowRight className="w-3.5 h-3.5 text-[#64748B]" />
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-2 pt-2 border-t border-[#E5E7EB]">
              <label className="text-xs font-semibold text-[#111827]">Flow Parameters</label>
              <div className="space-y-2">
                {Object.keys(flowInputs).map((k) => (
                  <div key={k} className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-mono text-[#64748B] truncate max-w-[120px]">{k}</span>
                    <input
                      type="number"
                      value={flowInputs[k]}
                      onChange={(e) =>
                        setFlowInputs({ ...flowInputs, [k]: parseFloat(e.target.value) || 0 })
                      }
                      className="w-24 px-2 py-1 text-right font-mono text-xs border border-[#E5E7EB] rounded bg-[#F8FAFC] text-[#111827] focus:outline-none focus:border-[#2563EB]"
                    />
                  </div>
                ))}
              </div>
            </div>

            <Button
              onClick={handleExplainFlow}
              disabled={localLoading}
              className="w-full flex items-center justify-center gap-1.5 mt-2"
            >
              <Sparkles className={`w-3.5 h-3.5 ${localLoading ? "animate-spin" : ""}`} />
              <span>Compute Local SHAP</span>
            </Button>
          </Card>

          
          <div className="lg:col-span-2 space-y-4">
            {localData && (
              <>
                
                <Card className="p-5">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#E5E7EB] pb-4">
                    <div>
                      <div className="text-xs text-[#64748B]">Predicted Decision Verdict</div>
                      <div className="text-lg font-bold text-[#111827] mt-0.5 flex items-center gap-2">
                        {localData.predicted_probability >= 0.5 ? (
                          <Badge variant="attack" className="text-xs">
                            ATTACK SUSPECTED
                          </Badge>
                        ) : (
                          <Badge variant="normal" className="text-xs">
                            NORMAL / BENIGN
                          </Badge>
                        )}
                        <span className="font-mono text-sm text-[#111827]">
                          Confidence: {(localData.predicted_probability * 100).toFixed(1)}%
                        </span>
                      </div>
                    </div>

                    <div className="text-right">
                      <div className="text-xs text-[#64748B]">Base &rarr; Output Probability</div>
                      <div className="text-xs font-mono font-bold text-[#111827] mt-1">
                        {localData.base_value.toFixed(4)} &rarr; {localData.output_value.toFixed(4)}
                      </div>
                    </div>
                  </div>

                  
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mt-4 text-xs">
                    <div className="p-3 bg-[#FEF2F2] border border-[#FEE2E2] rounded">
                      <span className="font-bold text-[#DC2626] block">Top Features Pushing Toward ATTACK:</span>
                      <ul className="mt-1.5 space-y-1">
                        {localData.top_features_pushing_attack.map((item, idx) => (
                          <li key={idx} className="flex justify-between items-center text-[11px] font-mono">
                            <span className="text-[#111827]">{item.feature_name} = {item.feature_value}</span>
                            <span className="font-bold text-[#DC2626]">+{item.contribution.toFixed(4)}</span>
                          </li>
                        ))}
                      </ul>
                    </div>

                    <div className="p-3 bg-[#F0FDF4] border border-[#DCFCE7] rounded">
                      <span className="font-bold text-[#16A34A] block">Top Features Pushing Toward BENIGN:</span>
                      <ul className="mt-1.5 space-y-1">
                        {localData.top_features_pushing_normal.map((item, idx) => (
                          <li key={idx} className="flex justify-between items-center text-[11px] font-mono">
                            <span className="text-[#111827]">{item.feature_name} = {item.feature_value}</span>
                            <span className="font-bold text-[#16A34A]">{item.contribution.toFixed(4)}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </Card>

                
                <Card>
                  <CardHeader
                    title="Feature Contribution Attributions (SHAP Force Breakdown)"
                    subtitle="Ranked impact of individual flow metrics on the final decision boundary"
                  />
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Flow Feature</TableHead>
                        <TableHead>Observed Value</TableHead>
                        <TableHead>SHAP Contribution</TableHead>
                        <TableHead>Push Direction</TableHead>
                        <TableHead className="w-36">Contribution Bar</TableHead>
                      </TableRow>
                    </TableHeader>
                    <tbody>
                      {localData.all_contributions.map((c, idx) => {
                        const isAttack = c.direction === "attack";
                        const barWidth = Math.min(Math.max(c.absolute_impact * 200, 5), 100);
                        return (
                          <TableRow key={idx}>
                            <TableCell className="font-mono text-xs font-semibold text-[#111827]">
                              {c.feature_name}
                            </TableCell>
                            <TableCell className="font-mono text-xs text-[#64748B]">
                              {c.feature_value}
                            </TableCell>
                            <TableCell
                              className={`font-mono text-xs font-bold ${
                                isAttack ? "text-[#DC2626]" : "text-[#16A34A]"
                              }`}
                            >
                              {c.contribution > 0 ? `+${c.contribution.toFixed(4)}` : c.contribution.toFixed(4)}
                            </TableCell>
                            <TableCell>
                              <Badge variant={isAttack ? "attack" : "normal"} className="text-[10px]">
                                {isAttack ? "Pushes ATTACK" : "Pushes BENIGN"}
                              </Badge>
                            </TableCell>
                            <TableCell>
                              <div className="w-full bg-[#F1F5F9] rounded-full h-2 overflow-hidden border border-[#E5E7EB]">
                                <div
                                  className={`h-2 rounded-full ${isAttack ? "bg-[#DC2626]" : "bg-[#16A34A]"}`}
                                  style={{ width: `${barWidth}%` }}
                                />
                              </div>
                            </TableCell>
                          </TableRow>
                        );
                      })}
                    </tbody>
                  </Table>
                </Card>
              </>
            )}
          </div>
        </div>
      )}

      
      {activeTab === "history" && (
        <Card>
          <CardHeader
            title="Explainability Audit History"
            subtitle="Chronological record of SHAP runs executed and registered in PostgreSQL"
            action={
              <Button size="sm" variant="outline" onClick={loadHistory} className="flex items-center gap-1.5 text-xs">
                <RefreshCw className={`w-3.5 h-3.5 ${historyLoading ? "animate-spin" : ""}`} />
                <span>Refresh History</span>
              </Button>
            }
          />
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Timestamp</TableHead>
                <TableHead>Model Version</TableHead>
                <TableHead>Type</TableHead>
                <TableHead>Baseline (E[f(x)])</TableHead>
                <TableHead>Output Value</TableHead>
                <TableHead>Features Analyzed</TableHead>
                <TableHead>Summary Notes</TableHead>
              </TableRow>
            </TableHeader>
            <tbody>
              {historyData.map((item) => (
                <TableRow key={item.id}>
                  <TableCell className="font-mono text-xs text-[#64748B]">
                    {item.created_at ? new Date(item.created_at).toLocaleString() : "Just now"}
                  </TableCell>
                  <TableCell className="font-mono text-xs font-medium text-[#111827]">
                    {item.model_name} ({item.version_string})
                  </TableCell>
                  <TableCell>
                    <Badge variant={item.explanation_type === "global" ? "training" : "normal"}>
                      {item.explanation_type.toUpperCase()}
                    </Badge>
                  </TableCell>
                  <TableCell className="font-mono text-xs">{item.baseline_value.toFixed(4)}</TableCell>
                  <TableCell className="font-mono text-xs">{item.output_value.toFixed(4)}</TableCell>
                  <TableCell className="font-mono text-xs">{item.feature_count} features</TableCell>
                  <TableCell className="text-xs text-[#64748B] max-w-xs truncate">
                    {item.summary_notes || "N/A"}
                  </TableCell>
                </TableRow>
              ))}
            </tbody>
          </Table>
        </Card>
      )}
    </div>
  );
}
