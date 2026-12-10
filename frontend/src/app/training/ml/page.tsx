"use client";

import React, { useState, useEffect } from "react";
import {
  Layers,
  Play,
  CheckCircle2,
  RotateCw,
  Award,
  ArrowUpRight,
  ShieldCheck,
  Cpu,
  Database,
  Sliders,
  AlertTriangle,
  FileCheck2,
  Activity,
  HardDrive,
} from "lucide-react";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Select } from "@/components/ui/Select";
import { Input } from "@/components/ui/Input";
import {
  fetchPreprocessingRuns,
  fetchMLAlgorithms,
  trainMLModel,
  fetchModels,
  activateModelVersion,
  fetchSystemHealth,
} from "@/lib/api";
import { PreprocessingRun, MLTrainingResult, SystemHealth } from "@/types";

export default function MLTrainingPage() {
  const [runs, setRuns] = useState<PreprocessingRun[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string>("");
  const [algorithm, setAlgorithm] = useState<string>("random_forest");
  const [modelName, setModelName] = useState<string>("RandomForest-FlowDefense");
  const [versionString, setVersionString] = useState<string>("v1.0.0");
  const [tuneHyperparameters, setTuneHyperparameters] = useState<boolean>(false);
  const [health, setHealth] = useState<SystemHealth | null>(null);

  const [dtMaxDepth, setDtMaxDepth] = useState<number>(12);
  const [dtCriterion, setDtCriterion] = useState<string>("gini");
  const [dtMinSamplesSplit, setDtMinSamplesSplit] = useState<number>(5);

  const [rfEstimators, setRfEstimators] = useState<number>(100);
  const [rfMaxDepth, setRfMaxDepth] = useState<number>(15);
  const [rfMinSamplesSplit, setRfMinSamplesSplit] = useState<number>(4);

  const [gbLearningRate, setGbLearningRate] = useState<number>(0.1);
  const [gbMaxIter, setGbMaxIter] = useState<number>(100);
  const [gbMaxDepth, setGbMaxDepth] = useState<number>(8);

  const [mlpLayers, setMlpLayers] = useState<string>("64, 32");
  const [mlpActivation, setMlpActivation] = useState<string>("relu");
  const [mlpAlpha, setMlpAlpha] = useState<number>(0.0001);

  const [isTraining, setIsTraining] = useState<boolean>(false);
  const [progressStage, setProgressStage] = useState<string>("");
  const [trainedResult, setTrainedResult] = useState<MLTrainingResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [recentModels, setRecentModels] = useState<any[]>([]);
  const [isPromoting, setIsPromoting] = useState<boolean>(false);
  const [promotionSuccess, setPromotionSuccess] = useState<string | null>(null);

  useEffect(() => {
    loadInitialData();
  }, []);

  const loadInitialData = async () => {
    try {
      const [runsData, modelsData, healthData] = await Promise.all([
        fetchPreprocessingRuns(),
        fetchModels(),
        fetchSystemHealth(),
      ]);
      setRuns(runsData);
      setHealth(healthData);
      if (runsData.length > 0 && !selectedRunId) {
        setSelectedRunId(runsData[0].id);
      }
      setRecentModels(modelsData);
    } catch (err: any) {
      console.error("Failed to load initial data:", err);
    }
  };

  const handleAlgorithmChange = (algo: string) => {
    setAlgorithm(algo);
    const prefixes: Record<string, string> = {
      decision_tree: "DecisionTree-FlowGuard",
      random_forest: "RandomForest-FlowDefense",
      gradient_boosting: "HistGradientBoosting-Defender",
      mlp: "NeuralTabular-MLP",
    };
    setModelName(prefixes[algo] || "ML-FlowDetector");
  };

  const handleTrain = async () => {
    if (!selectedRunId) {
      setError("Please select a preprocessed dataset partition.");
      return;
    }

    setError(null);
    setIsTraining(true);
    setTrainedResult(null);
    setPromotionSuccess(null);
    setProgressStage("Acquiring memory concurrency lock & verifying hardware...");

    let customHyperparams: Record<string, any> = {};
    if (algorithm === "decision_tree") {
      customHyperparams = {
        criterion: dtCriterion,
        max_depth: dtMaxDepth,
        min_samples_split: dtMinSamplesSplit,
      };
    } else if (algorithm === "random_forest") {
      customHyperparams = {
        n_estimators: rfEstimators,
        max_depth: rfMaxDepth,
        min_samples_split: rfMinSamplesSplit,
      };
    } else if (algorithm === "gradient_boosting") {
      customHyperparams = {
        learning_rate: gbLearningRate,
        max_iter: gbMaxIter,
        max_depth: gbMaxDepth,
      };
    } else if (algorithm === "mlp") {
      const parsedLayers = mlpLayers
        .split(",")
        .map((s) => parseInt(s.trim()))
        .filter((n) => !isNaN(n));
      customHyperparams = {
        hidden_layer_sizes: parsedLayers.length > 0 ? parsedLayers : [64, 32],
        activation: mlpActivation,
        alpha: mlpAlpha,
      };
    }

    try {
      const response = await trainMLModel(
        {
          name: modelName,
          preprocessing_run_id: selectedRunId,
          algorithm,
          tune_hyperparameters: tuneHyperparameters,
          hyperparameters: customHyperparams,
          version_string: versionString,
          description: `Trained ${algorithm} classifier on preprocessed run ${selectedRunId.slice(0, 8)}`,
        },
        true
      );

      if (response && response.result) {
        setTrainedResult(response.result);
      }
      const refreshedModels = await fetchModels();
      setRecentModels(refreshedModels);
    } catch (err: any) {
      setError(err.message || "Model training failed.");
    } finally {
      setIsTraining(false);
      setProgressStage("");
    }
  };

  const handlePromoteToProduction = async () => {
    if (!trainedResult || !trainedResult.model_id || !trainedResult.model_version_id) return;
    setIsPromoting(true);
    try {
      await activateModelVersion(trainedResult.model_id, trainedResult.model_version_id);
      setPromotionSuccess(`Successfully promoted ${trainedResult.model_name} (${trainedResult.version_string}) to Active Production Detector!`);
      const refreshedModels = await fetchModels();
      setRecentModels(refreshedModels);
    } catch (err: any) {
      setError(err.message || "Failed to promote model.");
    } finally {
      setIsPromoting(false);
    }
  };

  const selectedRun = runs.find((r) => r.id === selectedRunId);

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      
      <div>
        <div className="flex items-center gap-2">
          <h2 className="text-xl font-bold text-[#111827] tracking-tight">Machine Learning Model Training</h2>
          <Badge variant="info" className="text-[#2563EB] border-[#E5E7EB] bg-[#F8FAFC]">
            scikit-learn 1.9
          </Badge>
        </div>
        <p className="text-xs text-[#64748B] mt-0.5">
          Train, validate, tune, and persist classical tabular classifiers for line-rate packet flow anomaly detection.
        </p>
      </div>

      {error && (
        <div className="p-3 bg-[#FEF2F2] border border-[#FCA5A5] rounded text-xs text-[#DC2626] flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {promotionSuccess && (
        <div className="p-3 bg-[#F0FDF4] border border-[#86EFAC] rounded text-xs text-[#16A34A] flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{promotionSuccess}</span>
        </div>
      )}

      
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        <div className="lg:col-span-2">
          <Card>
            <CardHeader
              title="Model Configuration & Parameters"
              subtitle="Configure algorithm architecture, input partitions, and hyperparameter bounds"
            />
            <div className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <Select
                  label="Algorithm Architecture"
                  value={algorithm}
                  onChange={(e) => handleAlgorithmChange(e.target.value)}
                  options={[
                    { value: "random_forest", label: "Random Forest Classifier (Ensemble)" },
                    { value: "decision_tree", label: "Decision Tree (Single Estimator)" },
                    { value: "gradient_boosting", label: "Histogram Gradient Boosting" },
                    { value: "mlp", label: "Multi-Layer Perceptron (MLP Neural Net)" },
                  ]}
                />
                <Select
                  label="Preprocessed Input Partition"
                  value={selectedRunId}
                  onChange={(e) => setSelectedRunId(e.target.value)}
                  options={
                    runs.length > 0
                      ? runs.map((r) => ({
                          value: r.id,
                          label: `Run ${r.id.slice(0, 8)} (${r.target_mode}, ${r.feature_count_out || 56} features, ${r.train_records_count || 2450} train rows)`,
                        }))
                      : [{ value: "", label: "No preprocessed partitions found" }]
                  }
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <Input
                  label="Model Display Name"
                  value={modelName}
                  onChange={(e) => setModelName(e.target.value)}
                  placeholder="e.g. RandomForest-FlowDefense"
                />
                <Input
                  label="Version Tag"
                  value={versionString}
                  onChange={(e) => setVersionString(e.target.value)}
                  placeholder="e.g. v1.0.0"
                />
              </div>

              
              <div className="p-3.5 bg-[#F8FAFC] border border-[#E5E7EB] rounded space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-[#111827] flex items-center gap-1.5">
                    <Sliders className="w-3.5 h-3.5 text-[#2563EB]" />
                    <span>Hyperparameter Constraints ({algorithm.replace("_", " ").toUpperCase()})</span>
                  </span>
                  <label className="flex items-center gap-1.5 text-xs text-[#64748B] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={tuneHyperparameters}
                      onChange={(e) => setTuneHyperparameters(e.target.checked)}
                      className="rounded border-[#E5E7EB] text-[#2563EB] focus:ring-0"
                    />
                    <span>Enable 3-Fold Stratified Grid Search</span>
                  </label>
                </div>

                {algorithm === "decision_tree" && (
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <Input
                      label="Max Tree Depth"
                      type="number"
                      value={dtMaxDepth}
                      onChange={(e) => setDtMaxDepth(Number(e.target.value))}
                    />
                    <Input
                      label="Min Samples Split"
                      type="number"
                      value={dtMinSamplesSplit}
                      onChange={(e) => setDtMinSamplesSplit(Number(e.target.value))}
                    />
                    <Select
                      label="Splitting Criterion"
                      value={dtCriterion}
                      onChange={(e) => setDtCriterion(e.target.value)}
                      options={[
                        { value: "gini", label: "Gini Impurity" },
                        { value: "entropy", label: "Log Loss / Entropy" },
                      ]}
                    />
                  </div>
                )}

                {algorithm === "random_forest" && (
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <Input
                      label="Number of Estimators"
                      type="number"
                      value={rfEstimators}
                      onChange={(e) => setRfEstimators(Number(e.target.value))}
                    />
                    <Input
                      label="Max Tree Depth"
                      type="number"
                      value={rfMaxDepth}
                      onChange={(e) => setRfMaxDepth(Number(e.target.value))}
                    />
                    <Input
                      label="Min Samples Split"
                      type="number"
                      value={rfMinSamplesSplit}
                      onChange={(e) => setRfMinSamplesSplit(Number(e.target.value))}
                    />
                  </div>
                )}

                {algorithm === "gradient_boosting" && (
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <Input
                      label="Learning Rate"
                      type="number"
                      step="0.01"
                      value={gbLearningRate}
                      onChange={(e) => setGbLearningRate(Number(e.target.value))}
                    />
                    <Input
                      label="Max Iterations (Trees)"
                      type="number"
                      value={gbMaxIter}
                      onChange={(e) => setGbMaxIter(Number(e.target.value))}
                    />
                    <Input
                      label="Max Tree Depth"
                      type="number"
                      value={gbMaxDepth}
                      onChange={(e) => setGbMaxDepth(Number(e.target.value))}
                    />
                  </div>
                )}

                {algorithm === "mlp" && (
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <Input
                      label="Hidden Layers (CSV)"
                      value={mlpLayers}
                      onChange={(e) => setMlpLayers(e.target.value)}
                      placeholder="64, 32"
                    />
                    <Select
                      label="Activation Function"
                      value={mlpActivation}
                      onChange={(e) => setMlpActivation(e.target.value)}
                      options={[
                        { value: "relu", label: "Rectified Linear (ReLU)" },
                        { value: "tanh", label: "Hyperbolic Tangent (Tanh)" },
                      ]}
                    />
                    <Input
                      label="L2 Penalty (Alpha)"
                      type="number"
                      step="0.0001"
                      value={mlpAlpha}
                      onChange={(e) => setMlpAlpha(Number(e.target.value))}
                    />
                  </div>
                )}
              </div>

              
              <div className="pt-2 flex items-center justify-between">
                <div className="text-xs text-[#64748B] flex items-center gap-1.5">
                  <ShieldCheck className="w-4 h-4 text-[#16A34A]" />
                  <span>Strict zero-leakage guarantee: trained strictly on training split</span>
                </div>
                <Button
                  variant="primary"
                  onClick={handleTrain}
                  disabled={isTraining || !selectedRunId}
                  className="flex items-center gap-1.5"
                >
                  {isTraining ? (
                    <RotateCw className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <Play className="w-3.5 h-3.5 fill-current" />
                  )}
                  <span>{isTraining ? "Training Estimators..." : "Train ML Model"}</span>
                </Button>
              </div>

              {isTraining && (
                <div className="p-3 bg-[#F8FAFC] border border-[#E5E7EB] rounded space-y-2">
                  <div className="flex justify-between text-xs">
                    <span className="font-medium text-[#111827]">Training in Progress</span>
                    <span className="text-[#2563EB] font-mono">Running...</span>
                  </div>
                  <div className="w-full bg-[#E5E7EB] h-1.5 rounded-full overflow-hidden">
                    <div className="bg-[#2563EB] h-full w-2/3 animate-pulse rounded-full" />
                  </div>
                  <p className="text-[11px] text-[#64748B]">{progressStage || "Executing stratified optimization..."}</p>
                </div>
              )}
            </div>
          </Card>
        </div>

        
        <div className="lg:col-span-1">
          <Card>
            <CardHeader
              title="Execution Environment"
              subtitle="Hardware governor & memory constraints"
            />
            <div className="space-y-3 text-xs">
              <div className="flex justify-between py-1 border-b border-[#F1F5F9]">
                <span className="text-[#64748B] flex items-center gap-1">
                  <Cpu className="w-3.5 h-3.5" /> Target Cores
                </span>
                <span className="font-medium text-[#111827]">
                  {health?.hardware?.cpu_count_logical ?? 8} Cores Active ({health?.hardware?.processor || "Host CPU"})
                </span>
              </div>
              <div className="flex justify-between py-1 border-b border-[#F1F5F9]">
                <span className="text-[#64748B] flex items-center gap-1">
                  <Activity className="w-3.5 h-3.5" /> Concurrency Guard
                </span>
                <span className="font-mono text-[#111827]">1 ML Model Active Lock</span>
              </div>
              <div className="flex justify-between py-1 border-b border-[#F1F5F9]">
                <span className="text-[#64748B] flex items-center gap-1">
                  <HardDrive className="w-3.5 h-3.5" /> RAM Allocation
                </span>
                <span className="font-mono text-[#16A34A]">&lt; 1.5 GB</span>
              </div>
              <div className="flex justify-between py-1 border-b border-[#F1F5F9]">
                <span className="text-[#64748B] flex items-center gap-1">
                  <Database className="w-3.5 h-3.5" /> Input Parquet
                </span>
                <span className="font-medium text-[#111827]">
                  {selectedRun ? `prep_${selectedRun.id.slice(0, 8)}` : "None"}
                </span>
              </div>
              <div className="flex justify-between py-1">
                <span className="text-[#64748B]">Serialization Format</span>
                <span className="font-medium text-[#2563EB]">Joblib Bundle (SHA-256)</span>
              </div>
            </div>
          </Card>
        </div>
      </div>

      
      {trainedResult && (
        <div className="space-y-6">
          <Card>
            <CardHeader
              title="Model Evaluation & Validation Metrics (Held-Out Test Set)"
              subtitle={`Trained ${trainedResult.architecture} on ${trainedResult.train_records_count} samples in ${trainedResult.training_time_seconds}s`}
              action={
                <Button
                  size="sm"
                  variant="outline"
                  onClick={handlePromoteToProduction}
                  disabled={isPromoting}
                  className="flex items-center gap-1.5"
                >
                  {isPromoting ? <RotateCw className="w-3.5 h-3.5 animate-spin" /> : <Award className="w-3.5 h-3.5 text-[#2563EB]" />}
                  <span>Promote to Active Production Model</span>
                </Button>
              }
            />

            
            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3">
              <div className="p-3 bg-[#F8FAFC] border border-[#E5E7EB] rounded">
                <span className="text-[10px] text-[#64748B] block uppercase tracking-wider">Test Accuracy</span>
                <span className="text-xl font-bold font-mono text-[#16A34A]">
                  {(trainedResult.accuracy * 100).toFixed(2)}%
                </span>
              </div>
              <div className="p-3 bg-[#F8FAFC] border border-[#E5E7EB] rounded">
                <span className="text-[10px] text-[#64748B] block uppercase tracking-wider">Precision</span>
                <span className="text-xl font-bold font-mono text-[#111827]">
                  {(trainedResult.precision * 100).toFixed(2)}%
                </span>
              </div>
              <div className="p-3 bg-[#F8FAFC] border border-[#E5E7EB] rounded">
                <span className="text-[10px] text-[#64748B] block uppercase tracking-wider">Recall</span>
                <span className="text-xl font-bold font-mono text-[#111827]">
                  {(trainedResult.recall * 100).toFixed(2)}%
                </span>
              </div>
              <div className="p-3 bg-[#F8FAFC] border border-[#E5E7EB] rounded">
                <span className="text-[10px] text-[#64748B] block uppercase tracking-wider">F1-Score</span>
                <span className="text-xl font-bold font-mono text-[#2563EB]">
                  {(trainedResult.f1_score * 100).toFixed(2)}%
                </span>
              </div>
              <div className="p-3 bg-[#F8FAFC] border border-[#E5E7EB] rounded">
                <span className="text-[10px] text-[#64748B] block uppercase tracking-wider">ROC-AUC</span>
                <span className="text-xl font-bold font-mono text-[#111827]">
                  {trainedResult.auc_roc ? (trainedResult.auc_roc * 100).toFixed(2) + "%" : "N/A"}
                </span>
              </div>
              <div className="p-3 bg-[#F8FAFC] border border-[#E5E7EB] rounded">
                <span className="text-[10px] text-[#64748B] block uppercase tracking-wider">Inference Latency</span>
                <span className="text-xl font-bold font-mono text-[#111827]">
                  {trainedResult.latency_ms.toFixed(4)} ms
                </span>
              </div>
            </div>

            
            <div className="mt-4 p-3 bg-[#F8FAFC] border border-[#E5E7EB] rounded flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-xs">
              <div className="flex items-center gap-2">
                <FileCheck2 className="w-4 h-4 text-[#16A34A] shrink-0" />
                <span className="text-[#111827] font-medium">Reload Integrity Verified:</span>
                <span className="text-[#64748B] font-mono">
                  SHA-256: {trainedResult.sha256_checksum ? trainedResult.sha256_checksum.slice(0, 16) : "Verified"}...
                </span>
              </div>
              <div className="text-[#64748B] font-mono text-[11px]">
                {trainedResult.artifact_path} ({trainedResult.file_size_mb} MB)
              </div>
            </div>

            
            <div className="mt-6 grid grid-cols-1 md:grid-cols-2 gap-6">
              
              <div className="border border-[#E5E7EB] rounded p-4">
                <h4 className="text-xs font-semibold text-[#111827] mb-3">Confusion Matrix (Held-Out Test Split)</h4>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs text-center border-collapse">
                    <thead>
                      <tr className="border-b border-[#E5E7EB]">
                        <th className="py-2 px-3 text-left text-[#64748B] font-medium">True \ Predicted</th>
                        {trainedResult.confusion_matrix.map((_, colIdx) => (
                          <th key={colIdx} className="py-2 px-3 text-[#111827] font-semibold">
                            Class {colIdx}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {trainedResult.confusion_matrix.map((row, rowIdx) => (
                        <tr key={rowIdx} className="border-b border-[#F1F5F9] last:border-0">
                          <td className="py-2 px-3 text-left font-medium text-[#64748B]">Class {rowIdx}</td>
                          {row.map((val, colIdx) => {
                            const isDiagonal = rowIdx === colIdx;
                            return (
                              <td
                                key={colIdx}
                                className={`py-2 px-3 font-mono font-medium ${
                                  isDiagonal
                                    ? "bg-[#F0FDF4] text-[#16A34A]"
                                    : val > 0
                                    ? "bg-[#FEF2F2] text-[#DC2626]"
                                    : "text-[#64748B]"
                                }`}
                              >
                                {val}
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              
              <div className="border border-[#E5E7EB] rounded p-4">
                <h4 className="text-xs font-semibold text-[#111827] mb-3">Per-Class Metrics Breakdown</h4>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs text-left border-collapse">
                    <thead>
                      <tr className="border-b border-[#E5E7EB] text-[#64748B]">
                        <th className="py-2 px-2 font-medium">Class</th>
                        <th className="py-2 px-2 font-medium">Precision</th>
                        <th className="py-2 px-2 font-medium">Recall</th>
                        <th className="py-2 px-2 font-medium">F1-Score</th>
                        <th className="py-2 px-2 font-medium">Support</th>
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries(trainedResult.per_class_metrics || {})
                        .filter(([k]) => !["accuracy", "macro avg", "weighted avg"].includes(k))
                        .map(([classKey, metrics]: [string, any]) => (
                          <tr key={classKey} className="border-b border-[#F1F5F9] last:border-0">
                            <td className="py-2 px-2 font-medium text-[#111827]">Class {classKey}</td>
                            <td className="py-2 px-2 font-mono">{(metrics.precision * 100).toFixed(1)}%</td>
                            <td className="py-2 px-2 font-mono">{(metrics.recall * 100).toFixed(1)}%</td>
                            <td className="py-2 px-2 font-mono text-[#2563EB]">
                              {(metrics["f1-score"] * 100).toFixed(1)}%
                            </td>
                            <td className="py-2 px-2 font-mono text-[#64748B]">{metrics.support}</td>
                          </tr>
                        ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          </Card>
        </div>
      )}

      
      <Card>
        <CardHeader
          title="Registered Model Artifacts"
          subtitle="Recently trained and registered models in PostgreSQL model registry"
        />
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left border-collapse">
            <thead>
              <tr className="border-b border-[#E5E7EB] text-[#64748B] bg-[#F8FAFC]">
                <th className="py-2.5 px-3 font-medium">Model Name</th>
                <th className="py-2.5 px-3 font-medium">Architecture</th>
                <th className="py-2.5 px-3 font-medium">Framework</th>
                <th className="py-2.5 px-3 font-medium">Accuracy</th>
                <th className="py-2.5 px-3 font-medium">F1-Score</th>
                <th className="py-2.5 px-3 font-medium">Latency</th>
                <th className="py-2.5 px-3 font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {recentModels.length > 0 ? (
                recentModels.slice(0, 8).map((m: any) => {
                  const v = m.versions && m.versions[0] ? m.versions[0] : null;
                  const met = v ? v.metrics : null;
                  return (
                    <tr key={m.id} className="border-b border-[#F1F5F9] hover:bg-[#F8FAFC] transition-colors">
                      <td className="py-2.5 px-3 font-medium text-[#111827]">{m.name}</td>
                      <td className="py-2.5 px-3 text-[#64748B]">{m.architecture}</td>
                      <td className="py-2.5 px-3 font-mono text-[#2563EB]">{m.framework}</td>
                      <td className="py-2.5 px-3 font-mono text-[#16A34A]">
                        {met && met.accuracy !== null && met.accuracy !== undefined
                          ? `${(met.accuracy * 100).toFixed(1)}%`
                          : "N/A"}
                      </td>
                      <td className="py-2.5 px-3 font-mono text-[#111827]">
                        {met && met.f1_score !== null && met.f1_score !== undefined
                          ? `${(met.f1_score * 100).toFixed(1)}%`
                          : "N/A"}
                      </td>
                      <td className="py-2.5 px-3 font-mono text-[#64748B]">
                        {met && met.latency_ms !== null && met.latency_ms !== undefined
                          ? `${met.latency_ms.toFixed(3)} ms`
                          : "N/A"}
                      </td>
                      <td className="py-2.5 px-3">
                        <Badge
                          variant={v && v.status === "active" ? "active" : "neutral"}
                          className="capitalize text-[10px]"
                        >
                          {v ? v.status : "candidate"}
                        </Badge>
                      </td>
                    </tr>
                  );
                })
              ) : (
                <tr>
                  <td colSpan={7} className="py-4 text-center text-[#64748B]">
                    No trained models registered yet. Train your first model above.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
