"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
  Plus,
  Search,
  Database,
  HardDrive,
  Trash2,
  CheckCircle2,
  Eye,
  ShieldCheck,
  AlertTriangle,
  DownloadCloud,
  Upload,
  Check,
  Layers,
  Sparkles,
} from "lucide-react";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Table, TableHeader, TableRow, TableHead, TableCell } from "@/components/ui/Table";
import { Modal } from "@/components/ui/Modal";
import { Input, Textarea } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import {
  fetchDatasets,
  fetchDatasetCatalog,
  acquireDataset,
  uploadDataset,
  inspectDataset,
  selectDataset,
  deleteDataset,
} from "@/lib/api";
import { DatasetItem, DatasetCatalogItem, DatasetInspectionReport } from "@/types";

export default function DatasetsPage() {
  const [datasets, setDatasets] = useState<DatasetItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [catalog, setCatalog] = useState<DatasetCatalogItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [formatFilter, setFormatFilter] = useState("ALL");
  const [actionError, setActionError] = useState<string | null>(null);

  const [isIngestModalOpen, setIsIngestModalOpen] = useState(false);
  const [ingestTab, setIngestTab] = useState<"catalog" | "upload">("catalog");
  const [selectedCatalogId, setSelectedCatalogId] = useState("unsw-nb15");
  const [sampleOnly, setSampleOnly] = useState(true);
  const [isAcquiring, setIsAcquiring] = useState(false);

  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadName, setUploadName] = useState("");
  const [uploadDesc, setUploadDesc] = useState("");
  const [uploadTargetCol, setUploadTargetCol] = useState("");
  const [isUploading, setIsUploading] = useState(false);

  const [inspectModalOpen, setInspectModalOpen] = useState(false);
  const [inspectionReport, setInspectionReport] = useState<DatasetInspectionReport | null>(null);
  const [inspecting, setInspecting] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [dsRes, catRes] = await Promise.all([
        fetchDatasets(page, 100, "ALL"),
        fetchDatasetCatalog(),
      ]);
      setDatasets(dsRes.items);
      setTotal(dsRes.total);
      setCatalog(catRes);
      if (catRes.length > 0 && !selectedCatalogId) {
        setSelectedCatalogId(catRes[0].id);
      }
    } catch (err: any) {
      console.error("Error loading dataset intelligence:", err);
      setActionError(err.message || "Failed to load datasets.");
    } finally {
      setLoading(false);
    }
  }, [page, selectedCatalogId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleAcquire = async () => {
    setActionError(null);
    setIsAcquiring(true);
    try {
      await acquireDataset(selectedCatalogId, sampleOnly);
      await loadData();
      setIsIngestModalOpen(false);
    } catch (err: any) {
      setActionError(err.message || "Acquisition failed. Check storage headroom.");
    } finally {
      setIsAcquiring(false);
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile || !uploadName) {
      setActionError("Please select a file and provide a dataset name.");
      return;
    }
    setActionError(null);
    setIsUploading(true);
    try {
      const formData = new FormData();
      formData.append("file", uploadFile);
      formData.append("name", uploadName);
      if (uploadDesc) formData.append("description", uploadDesc);
      if (uploadTargetCol) formData.append("target_column", uploadTargetCol);

      await uploadDataset(formData);
      await loadData();
      setIsIngestModalOpen(false);
      setUploadFile(null);
      setUploadName("");
      setUploadDesc("");
      setUploadTargetCol("");
    } catch (err: any) {
      setActionError(err.message || "Failed to upload dataset.");
    } finally {
      setIsUploading(false);
    }
  };

  const handleInspect = async (id: string) => {
    setInspecting(true);
    setInspectModalOpen(true);
    setInspectionReport(null);
    try {
      const report = await inspectDataset(id);
      setInspectionReport(report);
    } catch (err: any) {
      setActionError(err.message || "Failed to inspect dataset.");
    } finally {
      setInspecting(false);
    }
  };

  const handleSelect = async (id: string) => {
    try {
      await selectDataset(id);
      await loadData();
    } catch (err: any) {
      setActionError(err.message || "Failed to select dataset.");
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Are you sure you want to delete this dataset? The local file will be removed.")) return;
    try {
      await deleteDataset(id);
      await loadData();
    } catch (err: any) {
      setActionError(err.message || "Failed to delete dataset.");
    }
  };

  const filtered = datasets.filter((d) => {
    const matchesSearch = d.name.toLowerCase().includes(search.toLowerCase());
    const matchesFormat = formatFilter === "ALL" || d.format.toUpperCase() === formatFilter;
    return matchesSearch && matchesFormat;
  });

  const selectedCatalogItem = catalog.find((c) => c.id === selectedCatalogId) || catalog[0];

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-[#111827] tracking-tight">Dataset Intelligence Repository</h2>
          <p className="text-xs text-[#64748B] mt-0.5">
            Acquire institutional benchmarks (UNSW-NB15, CIC-IDS2017, CSE-CIC-IDS2018, BoT-IoT, CIC-DDoS2019, ToN-IoT) or ingest custom telemetry.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button onClick={() => { setActionError(null); setIsIngestModalOpen(true); }} className="flex items-center gap-1.5 self-start">
            <Plus className="w-3.5 h-3.5" />
            <span>Acquire / Ingest Dataset</span>
          </Button>
        </div>
      </div>

      {actionError && (
        <div className="bg-[#FEF2F2] border border-[#FCA5A5] rounded p-3 flex items-start gap-2.5 text-xs text-[#DC2626]">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <div className="flex-1">{actionError}</div>
          <button onClick={() => setActionError(null)} className="text-[#64748B] hover:text-[#111827] font-semibold">✕</button>
        </div>
      )}

      
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <Card>
          <div className="flex justify-between items-center mb-1">
            <span className="text-xs text-[#64748B]">Total Registered</span>
            <Database className="w-4 h-4 text-[#2563EB]" />
          </div>
          <div className="text-2xl font-bold text-[#111827]">{total}</div>
          <span className="text-[11px] text-[#64748B]">Catalog benchmarks & custom uploads</span>
        </Card>

        <Card>
          <div className="flex justify-between items-center mb-1">
            <span className="text-xs text-[#64748B]">Records on This Page</span>
            <CheckCircle2 className="w-4 h-4 text-[#16A34A]" />
          </div>
          <div className="text-2xl font-bold text-[#111827]">
            {datasets.reduce((acc, curr) => acc + (curr.row_count || 0), 0).toLocaleString()}
          </div>
          <span className="text-[11px] text-[#16A34A] font-medium">Ready for PyTorch DataLoader</span>
        </Card>

        <Card>
          <div className="flex justify-between items-center mb-1">
            <span className="text-xs text-[#64748B]">Storage on This Page</span>
            <HardDrive className="w-4 h-4 text-[#64748B]" />
          </div>
          <div className="text-2xl font-bold text-[#111827]">
            {datasets.reduce((acc, curr) => acc + (curr.file_size_mb || 0), 0).toFixed(1)} MB
          </div>
          <span className="text-[11px] text-[#64748B]">20.0 GB Local SSD Quota</span>
        </Card>

        <Card>
          <div className="flex justify-between items-center mb-1">
            <span className="text-xs text-[#64748B]">Training Target Selection</span>
            <ShieldCheck className="w-4 h-4 text-[#2563EB]" />
          </div>
          <div className="text-sm font-bold text-[#111827] truncate">
            {datasets.find((d) => d.is_selected)?.name || "None Selected"}
          </div>
          <span className="text-[11px] text-[#2563EB]">Active source for ML/DL models</span>
        </Card>
      </div>

      
      <Card>
        <CardHeader
          title="Cybersecurity Datasets"
          subtitle="Pre-indexed network flow telemetry with deep schemas, provenance, and quality ratings"
          action={
            <div className="flex items-center gap-2">
              <div className="relative w-56">
                <Search className="w-3.5 h-3.5 text-[#94A3B8] absolute left-2.5 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  placeholder="Filter datasets..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  className="w-full h-8 pl-8 pr-3 bg-white border border-[#E5E7EB] rounded text-xs text-[#111827] focus:outline-none focus:border-[#2563EB]"
                />
              </div>
              <select
                value={formatFilter}
                onChange={(e) => setFormatFilter(e.target.value)}
                className="h-8 px-2 bg-white border border-[#E5E7EB] rounded text-xs text-[#64748B] focus:outline-none"
              >
                <option value="ALL">All Formats</option>
                <option value="CSV">CSV</option>
                <option value="PCAP">PCAP</option>
                <option value="PARQUET">Parquet</option>
              </select>
            </div>
          }
        />

        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Dataset Name</TableHead>
              <TableHead>Source Type</TableHead>
              <TableHead>Format</TableHead>
              <TableHead>File Size</TableHead>
              <TableHead>Records</TableHead>
              <TableHead>Features</TableHead>
              <TableHead>Target Column</TableHead>
              <TableHead>Quality Score</TableHead>
              <TableHead>Selection</TableHead>
              <TableHead>Actions</TableHead>
            </TableRow>
          </TableHeader>
          <tbody>
            {filtered.length === 0 ? (
              <TableRow>
                <TableCell colSpan={10} className="text-center py-8 text-[#64748B]">
                  {loading ? "Loading datasets..." : "No datasets found. Acquire an institutional benchmark above."}
                </TableCell>
              </TableRow>
            ) : (
              filtered.map((ds) => (
                <TableRow key={ds.id}>
                  <TableCell className="font-medium">
                    <div className="flex items-center gap-2">
                      <Database className="w-3.5 h-3.5 text-[#2563EB]" />
                      <span className="font-semibold text-[#111827]">{ds.name}</span>
                    </div>
                  </TableCell>
                  <TableCell>
                    <span className="text-[11px] text-[#64748B]">
                      {ds.source_type === "institutional_catalog"
                        ? "Institutional Catalog"
                        : ds.source_type === "local_raw"
                          ? "Local Raw File"
                          : "Manual Upload"}
                    </span>
                  </TableCell>
                  <TableCell>
                    <span className="font-mono text-[11px] text-[#64748B] bg-[#F8FAFC] border border-[#E5E7EB] px-1.5 py-0.5 rounded">
                      {ds.format.toUpperCase()}
                    </span>
                  </TableCell>
                  <TableCell className="font-mono text-[11px]">{ds.file_size_mb.toFixed(2)} MB</TableCell>
                  <TableCell className="font-mono text-[11px]">{(ds.row_count || 0).toLocaleString()}</TableCell>
                  <TableCell className="font-mono text-[11px]">{ds.feature_count || 0}</TableCell>
                  <TableCell className="font-mono text-[11px] text-[#2563EB]">{ds.target_column || "—"}</TableCell>
                  <TableCell>
                    {ds.metadata_rel?.quality_score !== undefined ? (
                      <span className="font-mono text-[11px] font-semibold text-[#16A34A]">
                        {ds.metadata_rel.quality_score.toFixed(0)}%
                      </span>
                    ) : (
                      <span className="text-[11px] text-[#94A3B8]">—</span>
                    )}
                  </TableCell>
                  <TableCell>
                    {ds.is_selected ? (
                      <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#2563EB] bg-[#EFF6FF] border border-[#BFDBFE] px-2 py-0.5 rounded">
                        <Check className="w-3 h-3" />
                        Selected
                      </span>
                    ) : (
                      <button
                        onClick={() => handleSelect(ds.id)}
                        className="text-[11px] text-[#64748B] hover:text-[#2563EB] border border-[#E5E7EB] hover:border-[#2563EB] px-2 py-0.5 rounded transition-colors"
                      >
                        Set Active
                      </button>
                    )}
                  </TableCell>
                  <TableCell>
                    <div className="flex items-center gap-1.5">
                      <button
                        onClick={() => handleInspect(ds.id)}
                        title="Deep Metadata Inspection"
                        className="p-1 text-[#64748B] hover:text-[#2563EB] rounded transition-colors"
                      >
                        <Eye className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => handleDelete(ds.id)}
                        title="Delete Dataset"
                        className="p-1 text-[#64748B] hover:text-[#DC2626] rounded transition-colors"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </TableCell>
                </TableRow>
              ))
            )}
          </tbody>
        </Table>
      </Card>

      {total > 100 && (
        <div className="flex items-center justify-between text-xs text-[#64748B]">
          <span>
            Showing {(page - 1) * 100 + 1} to {Math.min(page * 100, total)} of {total} datasets
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setPage((currentPage) => Math.max(1, currentPage - 1))}
              disabled={page === 1 || loading}
              className="rounded border border-[#E5E7EB] px-3 py-1.5 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Previous
            </button>
            <button
              type="button"
              onClick={() => setPage((currentPage) => Math.min(Math.ceil(total / 100), currentPage + 1))}
              disabled={page >= Math.ceil(total / 100) || loading}
              className="rounded border border-[#E5E7EB] px-3 py-1.5 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Next
            </button>
          </div>
        </div>
      )}

      
      <Modal
        isOpen={isIngestModalOpen}
        onClose={() => setIsIngestModalOpen(false)}
        title="Acquire or Ingest Dataset"
        description="Select an institutional cybersecurity benchmark with verified provenance or upload a custom CSV capture."
      >
        <div className="space-y-4 text-xs">
          
          <div className="flex border-b border-[#E5E7EB] gap-4 mb-4">
            <button
              onClick={() => setIngestTab("catalog")}
              className={`pb-2 text-xs font-semibold border-b-2 transition-colors ${
                ingestTab === "catalog"
                  ? "border-[#2563EB] text-[#2563EB]"
                  : "border-transparent text-[#64748B] hover:text-[#111827]"
              }`}
            >
              Institutional Catalog (6 Supported)
            </button>
            <button
              onClick={() => setIngestTab("upload")}
              className={`pb-2 text-xs font-semibold border-b-2 transition-colors ${
                ingestTab === "upload"
                  ? "border-[#2563EB] text-[#2563EB]"
                  : "border-transparent text-[#64748B] hover:text-[#111827]"
              }`}
            >
              Manual CSV Upload
            </button>
          </div>

          {ingestTab === "catalog" ? (
            <div className="space-y-4">
              <div>
                <label className="block font-semibold text-[#111827] mb-1">Select Supported Dataset</label>
                <select
                  value={selectedCatalogId}
                  onChange={(e) => setSelectedCatalogId(e.target.value)}
                  className="w-full h-9 px-3 bg-white border border-[#E5E7EB] rounded text-xs text-[#111827] font-medium focus:outline-none focus:border-[#2563EB]"
                >
                  {catalog.map((cat) => (
                    <option key={cat.id} value={cat.id}>
                      {cat.name} — {cat.institution} ({cat.year})
                    </option>
                  ))}
                </select>
              </div>

              {selectedCatalogItem && (
                <div className="bg-[#F8FAFC] border border-[#E5E7EB] rounded p-3 space-y-2">
                  <div className="font-semibold text-[#111827]">{selectedCatalogItem.full_title}</div>
                  <p className="text-[11px] text-[#64748B]">{selectedCatalogItem.topology_description}</p>
                  <div className="grid grid-cols-2 gap-2 text-[11px] pt-1 border-t border-[#E5E7EB]">
                    <div>
                      <span className="text-[#64748B]">Origin Institution:</span>{" "}
                      <span className="font-medium text-[#111827]">{selectedCatalogItem.institution}</span>
                    </div>
                    <div>
                      <span className="text-[#64748B]">Capture Tool:</span>{" "}
                      <span className="font-medium text-[#111827]">{selectedCatalogItem.capture_tool}</span>
                    </div>
                    <div>
                      <span className="text-[#64748B]">Features:</span>{" "}
                      <span className="font-medium text-[#111827]">{selectedCatalogItem.feature_count} attributes</span>
                    </div>
                    <div>
                      <span className="text-[#64748B]">Attack Coverage:</span>{" "}
                      <span className="font-medium text-[#111827]">{selectedCatalogItem.attack_categories.length} categories</span>
                    </div>
                  </div>
                </div>
              )}

              
              <div className="border border-[#E5E7EB] rounded p-3 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[#111827]">Resource & Disk Safety</span>
                  <Badge variant="normal">Safety Buffer: 2.0 GB</Badge>
                </div>
                <div className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    id="sampleToggle"
                    checked={sampleOnly}
                    onChange={(e) => setSampleOnly(e.target.checked)}
                    className="rounded border-[#E5E7EB] text-[#2563EB] focus:ring-0"
                  />
                  <label htmlFor="sampleToggle" className="text-xs text-[#111827]">
                    Acquire lightweight representative sample slice (~{selectedCatalogItem?.download_size_sample_mb || 3} MB, {selectedCatalogItem?.sample_records_count || 3500} flows)
                  </label>
                </div>
                <p className="text-[11px] text-[#64748B]">
                  Recommended for local host drive preservation. Full downloads can exceed 8-16 GB.
                </p>
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-[#E5E7EB]">
                <Button variant="outline" onClick={() => setIsIngestModalOpen(false)}>Cancel</Button>
                <Button onClick={handleAcquire} disabled={isAcquiring} className="flex items-center gap-1.5">
                  <DownloadCloud className="w-3.5 h-3.5" />
                  <span>{isAcquiring ? "Acquiring..." : "Acquire Benchmark"}</span>
                </Button>
              </div>
            </div>
          ) : (
            <form onSubmit={handleUpload} className="space-y-4">
              <div>
                <label className="block font-semibold text-[#111827] mb-1">Dataset File (CSV)</label>
                <input
                  type="file"
                  accept=".csv"
                  onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                  className="w-full text-xs text-[#64748B] file:mr-3 file:py-1.5 file:px-3 file:rounded file:border file:border-[#E5E7EB] file:text-xs file:font-semibold file:bg-[#F8FAFC] file:text-[#111827] hover:file:bg-[#F1F5F9]"
                />
              </div>

              <div>
                <label className="block font-semibold text-[#111827] mb-1">Dataset Name</label>
                <Input
                  value={uploadName}
                  onChange={(e) => setUploadName(e.target.value)}
                  placeholder="e.g. Edge Firewall Traffic - Friday"
                  required
                />
              </div>

              <div>
                <label className="block font-semibold text-[#111827] mb-1">Target Column (Optional)</label>
                <Input
                  value={uploadTargetCol}
                  onChange={(e) => setUploadTargetCol(e.target.value)}
                  placeholder="e.g. Label, attack_cat, class (auto-detected if empty)"
                />
              </div>

              <div>
                <label className="block font-semibold text-[#111827] mb-1">Description (Optional)</label>
                <Textarea
                  value={uploadDesc}
                  onChange={(e) => setUploadDesc(e.target.value)}
                  placeholder="Notes on capture environment, sniffing duration, or IP topology..."
                />
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-[#E5E7EB]">
                <Button variant="outline" type="button" onClick={() => setIsIngestModalOpen(false)}>Cancel</Button>
                <Button type="submit" disabled={isUploading} className="flex items-center gap-1.5">
                  <Upload className="w-3.5 h-3.5" />
                  <span>{isUploading ? "Uploading & Inspecting..." : "Upload Dataset"}</span>
                </Button>
              </div>
            </form>
          )}
        </div>
      </Modal>

      
      <Modal
        isOpen={inspectModalOpen}
        onClose={() => setInspectModalOpen(false)}
        title={inspectionReport ? `Deep Inspection: ${inspectionReport.name}` : "Inspecting Dataset..."}
        description="Comprehensive feature schema, data types, missing/infinite rates, duplicate detection, and canonical attack taxonomy coverage."
      >
        <div className="space-y-4 text-xs max-h-[75vh] overflow-y-auto pr-1">
          {inspecting ? (
            <div className="py-12 text-center text-[#64748B]">Executing deep feature inspection...</div>
          ) : inspectionReport ? (
            <>
              
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-[#F8FAFC] border border-[#E5E7EB] rounded p-3">
                <div>
                  <span className="text-[11px] text-[#64748B]">Quality Rating</span>
                  <div className="text-lg font-bold text-[#16A34A]">{inspectionReport.quality_score.toFixed(0)}%</div>
                  <span className="text-[10px] text-[#64748B]">Algorithmic composite</span>
                </div>
                <div>
                  <span className="text-[11px] text-[#64748B]">Missing Rate</span>
                  <div className="text-lg font-bold text-[#111827]">{inspectionReport.missing_percentage.toFixed(2)}%</div>
                  <span className="text-[10px] text-[#64748B]">{inspectionReport.missing_percentage === 0 ? "Complete (0 nulls)" : "Needs imputation"}</span>
                </div>
                <div>
                  <span className="text-[11px] text-[#64748B]">Duplicate Rows</span>
                  <div className="text-lg font-bold text-[#111827]">{inspectionReport.duplicate_count} ({inspectionReport.duplicate_percentage.toFixed(1)}%)</div>
                  <span className="text-[10px] text-[#64748B]">Exact flow duplicates</span>
                </div>
                <div>
                  <span className="text-[11px] text-[#64748B]">Infinite Values</span>
                  <div className="text-lg font-bold text-[#111827]">{inspectionReport.total_infinite_values}</div>
                  <span className="text-[10px] text-[#64748B]">Flow duration / rate infs</span>
                </div>
              </div>

              
              <div className="border border-[#E5E7EB] rounded p-3 space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[#111827]">Target Classification Attribute</span>
                  <Badge variant="normal">Confidence: {(inspectionReport.target_identification.confidence_score * 100).toFixed(0)}%</Badge>
                </div>
                <div className="text-xs">
                  <span className="text-[#64748B]">Identified Target:</span>{" "}
                  <span className="font-mono font-semibold text-[#2563EB]">{inspectionReport.target_column || "None"}</span>
                </div>
                <p className="text-[11px] text-[#64748B]">{inspectionReport.target_identification.reason}</p>
                {inspectionReport.target_identification.candidates?.length > 1 && (
                  <div className="text-[11px] text-[#64748B]">
                    Alternative Candidates: {inspectionReport.target_identification.candidates.join(", ")}
                  </div>
                )}
              </div>

              
              <div className="border border-[#E5E7EB] rounded p-3 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[#111827]">Canonical Cyber Attack Taxonomy Coverage</span>
                  <span className="text-[11px] font-semibold text-[#2563EB]">
                    {inspectionReport.attack_coverage.covered_count} of {inspectionReport.attack_coverage.canonical_taxonomy_total} Categories Covered
                  </span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {inspectionReport.attack_coverage.covered_categories.map((cat) => (
                    <span key={cat} className="inline-flex items-center gap-1 text-[11px] font-medium bg-[#F0FDF4] text-[#16A34A] border border-[#BBF7D0] px-2 py-0.5 rounded">
                      <Check className="w-3 h-3" />
                      {cat}
                    </span>
                  ))}
                  {inspectionReport.attack_coverage.missing_categories.map((cat) => (
                    <span key={cat} className="inline-flex items-center gap-1 text-[11px] font-medium bg-[#F8FAFC] text-[#94A3B8] border border-[#E5E7EB] px-2 py-0.5 rounded">
                      ✕ {cat}
                    </span>
                  ))}
                </div>
              </div>

              
              <div className="border border-[#E5E7EB] rounded p-3 space-y-2">
                <span className="font-semibold text-[#111827]">Class Distribution ({inspectionReport.target_column})</span>
                <div className="space-y-1.5">
                  {Object.entries(inspectionReport.class_distribution).map(([className, count]) => {
                    const pct = ((count / Math.max(inspectionReport.row_count, 1)) * 100).toFixed(1);
                    const isBenign = className.toLowerCase().includes("normal") || className.toLowerCase().includes("benign");
                    return (
                      <div key={className} className="space-y-0.5">
                        <div className="flex justify-between text-[11px]">
                          <span className={`font-medium ${isBenign ? "text-[#16A34A]" : "text-[#DC2626]"}`}>{className}</span>
                          <span className="font-mono text-[#64748B]">{count.toLocaleString()} flows ({pct}%)</span>
                        </div>
                        <div className="w-full bg-[#F1F5F9] h-1.5 rounded overflow-hidden">
                          <div
                            className={`h-full ${isBenign ? "bg-[#16A34A]" : "bg-[#DC2626]"}`}
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              
              <div className="border border-[#E5E7EB] rounded p-3 space-y-2">
                <span className="font-semibold text-[#111827]">Feature Schema ({inspectionReport.feature_count} Columns)</span>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-1.5 max-h-48 overflow-y-auto font-mono text-[11px]">
                  {inspectionReport.column_names.map((col) => (
                    <div key={col} className="bg-[#F8FAFC] border border-[#F1F5F9] p-1.5 rounded flex items-center justify-between">
                      <span className="truncate text-[#111827]" title={col}>{col}</span>
                      <span className="text-[10px] text-[#64748B] shrink-0 ml-1">{inspectionReport.column_types[col]}</span>
                    </div>
                  ))}
                </div>
              </div>
            </>
          ) : (
            <div className="py-8 text-center text-[#DC2626]">Failed to load inspection report.</div>
          )}
        </div>
      </Modal>
    </div>
  );
}
