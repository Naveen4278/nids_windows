"use client";

import React, { useState, useEffect } from "react";
import {
  Sparkles,
  CheckCircle2,
  ShieldCheck,
  ArrowRight,
  Layers,
  Sliders,
  Check,
  AlertCircle,
  Cpu,
  DownloadCloud,
} from "lucide-react";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Select } from "@/components/ui/Select";
import { recommendDatasets, fetchDatasets, acquireDataset, selectDataset } from "@/lib/api";
import { DatasetRecommendation, DatasetItem } from "@/types";

export default function DatasetRecommendationPage() {
  const [topology, setTopology] = useState("enterprise");
  const [threatFocus, setThreatFocus] = useState("all_round");
  const [targetModel, setTargetModel] = useState("neural_1dcnn");
  const [recommendations, setRecommendations] = useState<DatasetRecommendation[]>([]);
  const [existingDatasets, setExistingDatasets] = useState<DatasetItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectingId, setSelectingId] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadRecommendations = async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const [recs, ds] = await Promise.all([
        recommendDatasets(topology, threatFocus, targetModel),
        fetchDatasets(1, 100, "ALL"),
      ]);
      setRecommendations(recs);
      setExistingDatasets(ds.items);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to calculate dataset recommendations.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRecommendations();
  }, [topology, threatFocus, targetModel]);

  const handleSelectOrAcquire = async (rec: DatasetRecommendation) => {
    setSelectingId(rec.dataset_id);
    setErrorMsg(null);
    setSuccessMsg(null);
    try {
      const existing = existingDatasets.find(
        (d) => d.name.toLowerCase().includes(rec.name.toLowerCase()) || d.source_type === rec.dataset_id
      );

      let targetId = existing?.id;
      if (!targetId) {
        const acquired = await acquireDataset(rec.dataset_id, true);
        targetId = acquired.id;
      }

      await selectDataset(targetId);
      setSuccessMsg(`Successfully designated ${rec.name} as the active training dataset!`);

      const refreshed = await fetchDatasets(1, 100, "ALL");
      setExistingDatasets(refreshed.items);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to select dataset.");
    } finally {
      setSelectingId(null);
    }
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      
      <div>
        <h2 className="text-xl font-bold text-[#111827] tracking-tight">Dataset Recommendation Engine</h2>
        <p className="text-xs text-[#64748B] mt-0.5">
          Multi-criteria algorithmic matching aligning your network architecture, priority threat vectors, and hardware compute constraints to the optimal training corpus.
        </p>
      </div>

      {successMsg && (
        <div className="bg-[#F0FDF4] border border-[#BBF7D0] rounded p-3 flex items-start gap-2.5 text-xs text-[#16A34A]">
          <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
          <div className="flex-1 font-medium">{successMsg}</div>
          <button onClick={() => setSuccessMsg(null)} className="text-[#64748B] hover:text-[#111827]">✕</button>
        </div>
      )}

      {errorMsg && (
        <div className="bg-[#FEF2F2] border border-[#FCA5A5] rounded p-3 flex items-start gap-2.5 text-xs text-[#DC2626]">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <div className="flex-1">{errorMsg}</div>
          <button onClick={() => setErrorMsg(null)} className="text-[#64748B] hover:text-[#111827]">✕</button>
        </div>
      )}

      
      <Card>
        <CardHeader
          title="Operational Profile & Threat Model Criteria"
          subtitle="Configure deployment requirements to dynamically score catalog candidates"
        />
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <Select
            label="Infrastructure Topology"
            value={topology}
            onChange={(e) => setTopology(e.target.value)}
            options={[
              { value: "enterprise", label: "Enterprise Campus (LAN/WLAN)" },
              { value: "cloud", label: "Multi-Cloud VPC / Kubernetes" },
              { value: "iot", label: "Industrial IoT / Embedded Sensors" },
              { value: "datacenter", label: "Edge Datacenter Core Switches" },
            ]}
          />
          <Select
            label="Priority Threat Vector"
            value={threatFocus}
            onChange={(e) => setThreatFocus(e.target.value)}
            options={[
              { value: "all_round", label: "Comprehensive Killchain (All-Round)" },
              { value: "dos", label: "DoS / DDoS & Volumetric Floods" },
              { value: "botnet", label: "Botnet Propagation & C2 Activity" },
              { value: "reconnaissance", label: "PortScan & Network Reconnaissance" },
              { value: "bruteforce", label: "Credential Stuffing & SSH/RDP Brute Force" },
              { value: "web", label: "Web Application Attacks (SQLi, XSS)" },
            ]}
          />
          <Select
            label="Target Neural / ML Architecture"
            value={targetModel}
            onChange={(e) => setTargetModel(e.target.value)}
            options={[
              { value: "neural_1dcnn", label: "PyTorch 1D-CNN (Temporal Conv1D)" },
              { value: "deep_mlp", label: "Residual Multi-Layer Perceptron (MLP)" },
              { value: "random_forest", label: "Random Forest Classifier" },
              { value: "xgboost", label: "LightGBM / XGBoost Gradient Boosting" },
            ]}
          />
        </div>
      </Card>

      
      <div className="space-y-4">
        {loading ? (
          <div className="py-12 text-center text-[#64748B] text-xs">Computing optimal dataset recommendations...</div>
        ) : (
          recommendations.map((rec, index) => {
            const isCurrentlySelected = existingDatasets.some(
              (d) => (d.name.toLowerCase().includes(rec.name.toLowerCase()) || d.source_type === rec.dataset_id) && d.is_selected
            );
            return (
              <Card key={rec.dataset_id} className="transition-all hover:border-[#2563EB]/40">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-3 border-b border-[#F1F5F9] mb-3">
                  <div className="flex items-center gap-3">
                    <div
                      className={`w-9 h-9 rounded-full flex items-center justify-center font-bold text-xs shrink-0 ${
                        rec.match_score >= 90
                          ? "bg-[#EFF6FF] text-[#2563EB] border border-[#BFDBFE]"
                          : rec.match_score >= 80
                          ? "bg-[#F0FDF4] text-[#16A34A] border border-[#BBF7D0]"
                          : "bg-[#F8FAFC] text-[#64748B] border border-[#E5E7EB]"
                      }`}
                    >
                      #{index + 1}
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <h3 className="text-sm font-bold text-[#111827]">{rec.name}</h3>
                        <Badge variant={rec.match_score >= 90 ? "normal" : rec.match_score >= 80 ? "info" : "training"}>
                          {rec.suitability}
                        </Badge>
                        {isCurrentlySelected && (
                          <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#2563EB] bg-[#EFF6FF] border border-[#BFDBFE] px-2 py-0.5 rounded">
                            <Check className="w-3 h-3" />
                            Active Selection
                          </span>
                        )}
                      </div>
                      <p className="text-[11px] text-[#64748B] mt-0.5">
                        {rec.institution} • {rec.feature_count} features • ~{rec.sample_size_mb} MB sample
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-4">
                    <div className="text-right">
                      <div className="text-xl font-bold text-[#111827]">{rec.match_score}%</div>
                      <div className="text-[10px] text-[#64748B] font-medium">Algorithmic Match Score</div>
                    </div>
                    <Button
                      onClick={() => handleSelectOrAcquire(rec)}
                      disabled={selectingId === rec.dataset_id || isCurrentlySelected}
                      className="flex items-center gap-1.5 h-8 text-xs shrink-0"
                    >
                      {isCurrentlySelected ? (
                        <>
                          <Check className="w-3.5 h-3.5" />
                          <span>Active Target</span>
                        </>
                      ) : selectingId === rec.dataset_id ? (
                        <span>Configuring...</span>
                      ) : (
                        <>
                          <ShieldCheck className="w-3.5 h-3.5" />
                          <span>Select for Training</span>
                        </>
                      )}
                    </Button>
                  </div>
                </div>

                
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 bg-[#F8FAFC] border border-[#F1F5F9] rounded p-2.5 mb-3 text-xs">
                  <div>
                    <span className="text-[10px] text-[#64748B]">Threat Alignment (40)</span>
                    <div className="font-mono font-semibold text-[#111827]">{rec.threat_alignment_score} / 40</div>
                  </div>
                  <div>
                    <span className="text-[10px] text-[#64748B]">Topology Match (25)</span>
                    <div className="font-mono font-semibold text-[#111827]">{rec.topology_alignment_score} / 25</div>
                  </div>
                  <div>
                    <span className="text-[10px] text-[#64748B]">Feature Richness (20)</span>
                    <div className="font-mono font-semibold text-[#111827]">{rec.feature_richness_score} / 20</div>
                  </div>
                  <div>
                    <span className="text-[10px] text-[#64748B]">Compute Feasibility (15)</span>
                    <div className="font-mono font-semibold text-[#16A34A]">{rec.resource_feasibility_score} / 15</div>
                  </div>
                </div>

                
                <div className="text-xs text-[#111827] mb-3 leading-relaxed">
                  <span className="font-semibold text-[#2563EB]">Recommendation Explanation:</span>{" "}
                  {rec.primary_reason}
                </div>

                
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs mb-3">
                  <div className="bg-white border border-[#E5E7EB] rounded p-2.5">
                    <span className="text-[10px] font-semibold text-[#64748B] block mb-0.5">Recommended Architecture</span>
                    <span className="font-medium text-[#111827] flex items-center gap-1.5">
                      <Cpu className="w-3.5 h-3.5 text-[#2563EB]" />
                      {rec.recommended_model}
                    </span>
                  </div>
                  <div className="bg-white border border-[#E5E7EB] rounded p-2.5">
                    <span className="text-[10px] font-semibold text-[#64748B] block mb-0.5">Recommended Preprocessing Recipe</span>
                    <span className="font-mono text-[11px] text-[#111827]">{rec.recommended_preprocessing}</span>
                  </div>
                </div>

                
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs pt-2 border-t border-[#F1F5F9]">
                  <div>
                    <span className="text-[10px] font-semibold text-[#16A34A] block mb-1">Key Strengths</span>
                    <ul className="space-y-0.5 text-[11px] text-[#64748B]">
                      {rec.pros.map((pro, i) => (
                        <li key={i} className="flex items-start gap-1.5">
                          <Check className="w-3 h-3 text-[#16A34A] shrink-0 mt-0.5" />
                          <span>{pro}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <span className="text-[10px] font-semibold text-[#D97706] block mb-1">Operational Caveats</span>
                    <ul className="space-y-0.5 text-[11px] text-[#64748B]">
                      {rec.cons.map((con, i) => (
                        <li key={i} className="flex items-start gap-1.5">
                          <span className="text-[#D97706] shrink-0">•</span>
                          <span>{con}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </Card>
            );
          })
        )}
      </div>
    </div>
  );
}
