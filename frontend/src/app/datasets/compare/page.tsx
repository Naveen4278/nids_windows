"use client";

import React, { useState, useEffect } from "react";
import {
  GitCompare,
  Check,
  AlertTriangle,
  Layers,
  ShieldCheck,
  AlertCircle,
  Database,
  ArrowRight,
  Info,
} from "lucide-react";
import { Card, CardHeader } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Table, TableHeader, TableRow, TableHead, TableCell } from "@/components/ui/Table";
import { fetchDatasets, compareDatasets } from "@/lib/api";
import { DatasetItem, DatasetComparisonResult } from "@/types";

export default function DatasetComparisonPage() {
  const [datasets, setDatasets] = useState<DatasetItem[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [comparison, setComparison] = useState<DatasetComparisonResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function init() {
      setLoading(true);
      try {
        const res = await fetchDatasets(1, 50, "ALL");
        setDatasets(res.items);
        if (res.items.length >= 2) {
          const initial = [res.items[0].id, res.items[1].id];
          setSelectedIds(initial);
          runComparison(initial);
        }
      } catch (err: any) {
        setError(err.message || "Failed to load datasets for comparison.");
      } finally {
        setLoading(false);
      }
    }
    init();
  }, []);

  const runComparison = async (ids: string[]) => {
    if (ids.length < 2) {
      setError("Please select at least 2 datasets to compare.");
      return;
    }
    setError(null);
    setComparing(true);
    try {
      const res = await compareDatasets(ids);
      setComparison(res);
    } catch (err: any) {
      setError(err.message || "Failed to compare datasets.");
    } finally {
      setComparing(false);
    }
  };

  const toggleDataset = (id: string) => {
    let next: string[];
    if (selectedIds.includes(id)) {
      if (selectedIds.length <= 2) {
        setError("At least 2 datasets must remain selected for cross-comparison.");
        return;
      }
      next = selectedIds.filter((item) => item !== id);
    } else {
      if (selectedIds.length >= 4) {
        setError("A maximum of 4 datasets can be compared simultaneously.");
        return;
      }
      next = [...selectedIds, id];
    }
    setSelectedIds(next);
    runComparison(next);
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-[#111827] tracking-tight">Dataset Comparison & Merge Validator</h2>
          <p className="text-xs text-[#64748B] mt-0.5">
            Cross-evaluate telemetry dimensionality, schema compatibility, and canonical cyber attack coverage across benchmark corpora.
          </p>
        </div>
      </div>

      {error && (
        <div className="bg-[#FEF2F2] border border-[#FCA5A5] rounded p-3 flex items-start gap-2.5 text-xs text-[#DC2626]">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <div className="flex-1">{error}</div>
          <button onClick={() => setError(null)} className="text-[#64748B] hover:text-[#111827]">✕</button>
        </div>
      )}

      
      <Card>
        <CardHeader
          title="Select Datasets for Cross-Evaluation (2 to 4 Datasets)"
          subtitle="Choose registered datasets to compute pairwise Jaccard feature overlaps and merge compatibility"
        />
        <div className="flex flex-wrap gap-2 pt-1">
          {datasets.map((d) => {
            const isSelected = selectedIds.includes(d.id);
            return (
              <button
                key={d.id}
                onClick={() => toggleDataset(d.id)}
                className={`flex items-center gap-2 px-3 py-1.5 rounded text-xs font-medium border transition-colors ${
                  isSelected
                    ? "bg-[#EFF6FF] border-[#2563EB] text-[#2563EB]"
                    : "bg-[#FFFFFF] border-[#E5E7EB] text-[#64748B] hover:text-[#111827] hover:border-[#94A3B8]"
                }`}
              >
                <div
                  className={`w-3.5 h-3.5 rounded border flex items-center justify-center ${
                    isSelected ? "bg-[#2563EB] border-[#2563EB] text-white" : "border-[#E5E7EB] bg-white"
                  }`}
                >
                  {isSelected && <Check className="w-2.5 h-2.5 stroke-[3]" />}
                </div>
                <span>{d.name}</span>
                <span className="font-mono text-[10px] text-[#94A3B8]">({d.format.toUpperCase()})</span>
              </button>
            );
          })}
        </div>
      </Card>

      
      {comparison && (
        <div
          className={`border rounded p-4 text-xs ${
            comparison.merge_safety.merge_compatible
              ? "bg-[#F0FDF4] border-[#BBF7D0] text-[#16A34A]"
              : "bg-[#FEF2F2] border-[#FCA5A5] text-[#111827]"
          }`}
        >
          <div className="flex items-start gap-3">
            {comparison.merge_safety.merge_compatible ? (
              <ShieldCheck className="w-5 h-5 text-[#16A34A] shrink-0 mt-0.5" />
            ) : (
              <AlertTriangle className="w-5 h-5 text-[#DC2626] shrink-0 mt-0.5" />
            )}
            <div className="space-y-1">
              <div className="font-bold flex items-center gap-2">
                <span>
                  {comparison.merge_safety.merge_compatible
                    ? "COMPATIBLE FEATURE SCHEMAS — MERGE SAFE"
                    : "STRICT MERGE POLICY ENFORCED — DO NOT MERGE INCOMPATIBLE DATASETS"}
                </span>
                <Badge variant={comparison.merge_safety.merge_compatible ? "normal" : "attack"}>
                  Min Overlap: {comparison.merge_safety.minimum_jaccard_overlap_pct}%
                </Badge>
              </div>
              <p className="text-[#64748B] leading-relaxed">
                {comparison.merge_safety.warning_message}
              </p>
            </div>
          </div>
        </div>
      )}

      
      {comparison && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {comparison.datasets.map((ds) => (
            <Card key={ds.id}>
              <CardHeader
                title={ds.name}
                subtitle={`${ds.format} • ${ds.row_count.toLocaleString()} flows`}
                action={
                  <Badge variant={ds.quality_score >= 90 ? "normal" : "training"}>
                    {ds.quality_score.toFixed(0)}% Score
                  </Badge>
                }
              />
              <div className="space-y-2.5 text-xs">
                <div className="flex justify-between py-1 border-b border-[#F1F5F9]">
                  <span className="text-[#64748B]">Attributes (Features)</span>
                  <span className="font-mono font-medium text-[#111827]">{ds.feature_count}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-[#F1F5F9]">
                  <span className="text-[#64748B]">File Size</span>
                  <span className="font-mono font-medium text-[#111827]">{ds.file_size_mb.toFixed(2)} MB</span>
                </div>
                <div className="flex justify-between py-1 border-b border-[#F1F5F9]">
                  <span className="text-[#64748B]">Target Column</span>
                  <span className="font-mono font-medium text-[#2563EB]">{ds.target_column || "—"}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-[#F1F5F9]">
                  <span className="text-[#64748B]">Attack Categories</span>
                  <span className="font-mono font-medium text-[#111827]">{ds.covered_attack_categories} of 8</span>
                </div>
                <div className="flex justify-between py-1 border-b border-[#F1F5F9]">
                  <span className="text-[#64748B]">Duplicate Flows</span>
                  <span className="font-mono font-medium text-[#111827]">{ds.duplicate_percentage.toFixed(1)}%</span>
                </div>
                <div className="flex justify-between py-1">
                  <span className="text-[#64748B]">Exclusive Features</span>
                  <span className="font-mono font-medium text-[#D97706]">{ds.exclusive_features_count}</span>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      
      {comparison && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          
          <Card>
            <CardHeader
              title="Pairwise Feature Compatibility Matrix"
              subtitle="Jaccard similarity index across column headers and flow attributes"
            />
            <div className="space-y-3">
              {Object.entries(comparison.feature_analysis.pairwise_compatibility).map(([pairKey, data]) => (
                <div key={pairKey} className="border border-[#E5E7EB] rounded p-3 text-xs space-y-1.5">
                  <div className="flex justify-between items-center">
                    <span className="font-semibold text-[#111827]">{pairKey}</span>
                    <Badge variant={data.is_compatible ? "normal" : "attack"}>
                      {data.jaccard_similarity_pct}% Jaccard Match
                    </Badge>
                  </div>
                  <div className="flex justify-between text-[11px] text-[#64748B]">
                    <span>Shared Columns: {data.shared_columns_count}</span>
                    <span>Status: {data.is_compatible ? "Merge Safe" : "Incompatible Schemas"}</span>
                  </div>
                  <div className="w-full bg-[#F1F5F9] h-1.5 rounded overflow-hidden">
                    <div
                      className={`h-full ${data.is_compatible ? "bg-[#16A34A]" : "bg-[#DC2626]"}`}
                      style={{ width: `${data.jaccard_similarity_pct}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </Card>

          
          <Card>
            <CardHeader
              title="Canonical Cyber Attack Taxonomy Coverage"
              subtitle="Side-by-side threat vector verification across selected datasets"
            />
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Threat Category</TableHead>
                  {comparison.datasets.map((d) => (
                    <TableHead key={d.id} className="text-center">{d.name}</TableHead>
                  ))}
                </TableRow>
              </TableHeader>
              <tbody>
                {Object.entries(comparison.attack_taxonomy_coverage_matrix).map(([category, coveredMap]) => (
                  <TableRow key={category}>
                    <TableCell className="font-medium text-xs">{category}</TableCell>
                    {comparison.datasets.map((d) => {
                      const isCovered = coveredMap[d.name];
                      return (
                        <TableCell key={d.id} className="text-center">
                          {isCovered ? (
                            <span className="inline-flex items-center justify-center w-5 h-5 rounded-full bg-[#F0FDF4] text-[#16A34A] border border-[#BBF7D0]">
                              <Check className="w-3 h-3 stroke-[2.5]" />
                            </span>
                          ) : (
                            <span className="inline-flex items-center justify-center w-5 h-5 rounded-full bg-[#F8FAFC] text-[#94A3B8] border border-[#E5E7EB]">
                              —
                            </span>
                          )}
                        </TableCell>
                      );
                    })}
                  </TableRow>
                ))}
              </tbody>
            </Table>
          </Card>
        </div>
      )}
    </div>
  );
}
