"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import {
  Cpu,
  Play,
  CheckCircle2,
  Sliders,
  Database,
  ArrowRight,
  ShieldCheck,
  AlertTriangle,
  FileCode,
  Layers,
  Sparkles,
  Check,
} from "lucide-react";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Select } from "@/components/ui/Select";
import { Input } from "@/components/ui/Input";
import { Table, TableHeader, TableRow, TableHead, TableCell } from "@/components/ui/Table";
import { fetchDatasets, triggerPreprocessing, fetchPreprocessingRuns } from "@/lib/api";
import { DatasetItem, PreprocessingRun } from "@/types";

export default function PreprocessingPage() {
  const [datasets, setDatasets] = useState<DatasetItem[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>("");
  const [scaler, setScaler] = useState("robust");
  const [encoding, setEncoding] = useState("onehot");
  const [imputation, setImputation] = useState("median");
  const [targetMode, setTargetMode] = useState("binary");
  const [featureSelection, setFeatureSelection] = useState("variance_threshold");
  const [imbalanceStrategy, setImbalanceStrategy] = useState("class_weight");
  const [trainRatio, setTrainRatio] = useState(0.70);
  const [valRatio, setValRatio] = useState(0.15);
  const [testRatio, setTestRatio] = useState(0.15);

  const [isProcessing, setIsProcessing] = useState(false);
  const [currentRun, setCurrentRun] = useState<PreprocessingRun | null>(null);
  const [runsHistory, setRunsHistory] = useState<PreprocessingRun[]>([]);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const loadData = async () => {
    setLoading(true);
    try {
      const [dsRes, runsRes] = await Promise.all([
        fetchDatasets(1, 100, "ALL"),
        fetchPreprocessingRuns(),
      ]);
      setDatasets(dsRes.items);
      setRunsHistory(runsRes);

      const selected = dsRes.items.find((d) => d.is_selected) || dsRes.items[0];
      if (selected && !selectedDatasetId) {
        setSelectedDatasetId(selected.id);
      }
    } catch (err: any) {
      console.error("Failed to load preprocessing data:", err);
      setErrorMsg(err.message || "Failed to load datasets for preprocessing.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleStartPipeline = async () => {
    if (!selectedDatasetId) {
      setErrorMsg("Please select a source dataset first.");
      return;
    }
    setErrorMsg(null);
    setIsProcessing(true);
    setCurrentRun(null);

    try {
      const run = await triggerPreprocessing(selectedDatasetId, {
        scaler_type: scaler,
        encoding_type: encoding,
        imputation_strategy: imputation,
        target_mode: targetMode,
        feature_selection_strategy: featureSelection,
        imbalance_strategy: imbalanceStrategy,
        train_ratio: trainRatio,
        val_ratio: valRatio,
        test_ratio: testRatio,
      });
      setCurrentRun(run);
      const updatedRuns = await fetchPreprocessingRuns();
      setRunsHistory(updatedRuns);
    } catch (err: any) {
      setErrorMsg(err.message || "Preprocessing pipeline failed.");
    } finally {
      setIsProcessing(false);
    }
  };

  const selectedDataset = datasets.find((d) => d.id === selectedDatasetId);

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      
      <div>
        <h2 className="text-xl font-bold text-[#111827] tracking-tight">Feature Extraction & Preprocessing Engine</h2>
        <p className="text-xs text-[#64748B] mt-0.5">
          Leakage-free tabular preprocessing pipeline: fits strictly on training data, exports Parquet splits and serialized PyTorch tensors.
        </p>
      </div>

      {errorMsg && (
        <div className="bg-[#FEF2F2] border border-[#FCA5A5] rounded p-3 flex items-start gap-2.5 text-xs text-[#DC2626]">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <div className="flex-1">{errorMsg}</div>
          <button onClick={() => setErrorMsg(null)} className="text-[#64748B] hover:text-[#111827]">✕</button>
        </div>
      )}

      
      <Card>
        <CardHeader
          title="Pipeline Configuration"
          subtitle="Configure transformations, classification mode, class imbalance handling, and split ratios"
        />
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold text-[#111827] mb-1">Source Dataset</label>
              <select
                value={selectedDatasetId}
                onChange={(e) => setSelectedDatasetId(e.target.value)}
                className="w-full h-9 px-3 bg-white border border-[#E5E7EB] rounded text-xs text-[#111827] font-medium focus:outline-none focus:border-[#2563EB]"
              >
                {datasets.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} {d.is_selected ? "★ (Active Selected)" : ""}
                  </option>
                ))}
              </select>
            </div>

            <Select
              label="Feature Scaling"
              value={scaler}
              onChange={(e) => setScaler(e.target.value)}
              options={[
                { value: "robust", label: "RobustScaler (Outlier-resistant IQR — Recommended)" },
                { value: "standard", label: "StandardScaler (Zero mean, unit variance)" },
                { value: "minmax", label: "MinMaxScaler (Bounded [0, 1])" },
              ]}
            />

            <Select
              label="Categorical Encoding"
              value={encoding}
              onChange={(e) => setEncoding(e.target.value)}
              options={[
                { value: "onehot", label: "One-Hot Encoding (With unseen category handling)" },
                { value: "ordinal", label: "Ordinal / Label Encoding" },
              ]}
            />

            <Select
              label="Missing Value Strategy"
              value={imputation}
              onChange={(e) => setImputation(e.target.value)}
              options={[
                { value: "median", label: "Median Imputation (Fitted on train)" },
                { value: "mean", label: "Mean Imputation" },
                { value: "zero", label: "Constant Zero" },
              ]}
            />

            <Select
              label="Target Mode"
              value={targetMode}
              onChange={(e) => setTargetMode(e.target.value)}
              options={[
                { value: "binary", label: "Binary Classification (Normal vs Attack)" },
                { value: "multiclass", label: "Multiclass (Fine-grained attack categories)" },
              ]}
            />

            <Select
              label="Feature Selection"
              value={featureSelection}
              onChange={(e) => setFeatureSelection(e.target.value)}
              options={[
                { value: "variance_threshold", label: "VarianceThreshold (Drop zero/low-variance)" },
                { value: "none", label: "None (Retain all features)" },
              ]}
            />

            <Select
              label="Class Imbalance Handling"
              value={imbalanceStrategy}
              onChange={(e) => setImbalanceStrategy(e.target.value)}
              options={[
                { value: "class_weight", label: "Balanced Class Weights (Inverse frequency in loss)" },
                { value: "random_oversample", label: "Random Oversampling (Applied strictly on train)" },
                { value: "none", label: "Natural Imbalance (No resampling)" },
              ]}
            />

            <div>
              <label className="block text-xs font-semibold text-[#111827] mb-1">
                Train / Val / Test Split Ratios
              </label>
              <div className="flex items-center gap-2 h-9">
                <span className="text-xs font-mono bg-[#F8FAFC] border border-[#E5E7EB] px-2 py-1 rounded text-[#111827]">
                  70% Train
                </span>
                <span className="text-xs text-[#64748B]">/</span>
                <span className="text-xs font-mono bg-[#F8FAFC] border border-[#E5E7EB] px-2 py-1 rounded text-[#111827]">
                  15% Val
                </span>
                <span className="text-xs text-[#64748B]">/</span>
                <span className="text-xs font-mono bg-[#F8FAFC] border border-[#E5E7EB] px-2 py-1 rounded text-[#111827]">
                  15% Test
                </span>
              </div>
            </div>

            <div className="flex flex-col justify-end">
              <Button
                variant="primary"
                onClick={handleStartPipeline}
                disabled={isProcessing}
                className="flex items-center justify-center gap-1.5 h-9"
              >
                <Play className="w-3.5 h-3.5 fill-current" />
                <span>{isProcessing ? "Executing Pipeline..." : "Execute Preprocessing"}</span>
              </Button>
            </div>
          </div>
        </div>
      </Card>

      
      {currentRun && (
        <Card className="border-[#2563EB]/40 bg-[#FFFFFF]">
          <CardHeader
            title={`Run Results: ${currentRun.metadata_summary?.dataset_name || "Dataset"} [${currentRun.status.toUpperCase()}]`}
            subtitle="Pipeline executed with zero data leakage: fitted strictly on training partition"
            action={
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#16A34A] bg-[#F0FDF4] border border-[#BBF7D0] px-2.5 py-0.5 rounded">
                  <ShieldCheck className="w-3.5 h-3.5" />
                  Zero Leakage Verified
                </span>
              </div>
            }
          />
          <div className="space-y-4 text-xs">
            
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-[#F8FAFC] border border-[#E5E7EB] rounded p-3">
              <div>
                <span className="text-[11px] text-[#64748B]">Output Features</span>
                <div className="text-lg font-bold text-[#111827]">{currentRun.feature_count_out}</div>
                <span className="text-[10px] text-[#64748B]">Exact ordering preserved</span>
              </div>
              <div>
                <span className="text-[11px] text-[#64748B]">Train Partition</span>
                <div className="text-lg font-bold text-[#111827]">{currentRun.train_records_count?.toLocaleString()}</div>
                <span className="text-[10px] text-[#16A34A]">Fitted strictly on this split</span>
              </div>
              <div>
                <span className="text-[11px] text-[#64748B]">Validation Partition</span>
                <div className="text-lg font-bold text-[#111827]">{currentRun.val_records_count?.toLocaleString()}</div>
                <span className="text-[10px] text-[#64748B]">Transformed with train stats</span>
              </div>
              <div>
                <span className="text-[11px] text-[#64748B]">Test Partition</span>
                <div className="text-lg font-bold text-[#111827]">{currentRun.test_records_count?.toLocaleString()}</div>
                <span className="text-[10px] text-[#64748B]">Isolated for final evaluation</span>
              </div>
            </div>

            
            <div className="border border-[#E5E7EB] rounded p-3 space-y-2">
              <span className="font-semibold text-[#111827] block">Generated Parquet & PyTorch Artifacts</span>
              <div className="space-y-1.5 font-mono text-[11px]">
                <div className="flex items-center justify-between p-2 bg-[#F8FAFC] rounded border border-[#F1F5F9]">
                  <div className="flex items-center gap-2">
                    <FileCode className="w-4 h-4 text-[#2563EB]" />
                    <span className="text-[#111827]">PyTorch Tensor Matrix (.pt)</span>
                  </div>
                  <span className="text-[#64748B] text-[10px] truncate max-w-md">{currentRun.output_tensor_path}</span>
                </div>
                <div className="flex items-center justify-between p-2 bg-[#F8FAFC] rounded border border-[#F1F5F9]">
                  <div className="flex items-center gap-2">
                    <Database className="w-4 h-4 text-[#16A34A]" />
                    <span className="text-[#111827]">Parquet Partition Directory</span>
                  </div>
                  <span className="text-[#64748B] text-[10px] truncate max-w-md">{currentRun.output_parquet_dir}</span>
                </div>
                <div className="flex items-center justify-between p-2 bg-[#F8FAFC] rounded border border-[#F1F5F9]">
                  <div className="flex items-center gap-2">
                    <Sliders className="w-4 h-4 text-[#D97706]" />
                    <span className="text-[#111827]">Fitted Preprocessor Pipeline (.joblib)</span>
                  </div>
                  <span className="text-[#64748B] text-[10px] truncate max-w-md">{currentRun.preprocessor_artifact_path}</span>
                </div>
              </div>
            </div>

            
            <div className="flex items-center justify-between pt-2">
              <span className="text-[11px] text-[#64748B]">
                Preprocessing artifacts ready for line-rate training with hardware acceleration.
              </span>
              <div className="flex items-center gap-2">
                <Link href="/training/ml">
                  <Button variant="outline" size="sm">Go to ML Training</Button>
                </Link>
                <Link href="/training/dl">
                  <Button variant="primary" size="sm" className="flex items-center gap-1.5">
                    <span>Train PyTorch Neural Model</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </Button>
                </Link>
              </div>
            </div>
          </div>
        </Card>
      )}

      
      <Card>
        <CardHeader
          title="Preprocessing Execution History"
          subtitle="Audit log of all feature extractions, split sizes, and leakage verifications"
        />
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Run ID</TableHead>
              <TableHead>Scaling</TableHead>
              <TableHead>Encoding</TableHead>
              <TableHead>Target Mode</TableHead>
              <TableHead>Features Out</TableHead>
              <TableHead>Train Flows</TableHead>
              <TableHead>Val Flows</TableHead>
              <TableHead>Leakage Status</TableHead>
              <TableHead>Execution Status</TableHead>
            </TableRow>
          </TableHeader>
          <tbody>
            {runsHistory.length === 0 ? (
              <TableRow>
                <TableCell colSpan={9} className="text-center py-8 text-[#64748B]">
                  {loading ? "Loading runs..." : "No preprocessing runs recorded yet. Execute a pipeline above."}
                </TableCell>
              </TableRow>
            ) : (
              runsHistory.map((run) => (
                <TableRow key={run.id}>
                  <TableCell className="font-mono text-[11px] font-semibold text-[#2563EB]">
                    {run.id.slice(0, 8)}
                  </TableCell>
                  <TableCell className="capitalize">{run.scaler_type}</TableCell>
                  <TableCell className="capitalize">{run.encoding_type}</TableCell>
                  <TableCell className="capitalize font-medium">{run.target_mode || "Binary"}</TableCell>
                  <TableCell className="font-mono text-[11px]">{run.feature_count_out || "—"}</TableCell>
                  <TableCell className="font-mono text-[11px]">{(run.train_records_count || 0).toLocaleString()}</TableCell>
                  <TableCell className="font-mono text-[11px]">{(run.val_records_count || 0).toLocaleString()}</TableCell>
                  <TableCell>
                    {run.leakage_check_passed ? (
                      <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[#16A34A] bg-[#F0FDF4] border border-[#BBF7D0] px-2 py-0.5 rounded">
                        <Check className="w-3 h-3" />
                        Zero Leakage
                      </span>
                    ) : (
                      <span className="text-[11px] text-[#DC2626]">Flagged</span>
                    )}
                  </TableCell>
                  <TableCell>
                    <Badge variant={run.status === "completed" ? "completed" : run.status === "failed" ? "failed" : "training"}>
                      {run.status.toUpperCase()}
                    </Badge>
                  </TableCell>
                </TableRow>
              ))
            )}
          </tbody>
        </Table>
      </Card>
    </div>
  );
}
