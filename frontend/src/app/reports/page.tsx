"use client";

import React, { useState, useEffect } from "react";
import {
  FileText,
  Download,
  Plus,
  CheckCircle2,
  ShieldCheck,
  HardDrive,
  RefreshCw,
  FileSpreadsheet,
  FileCode,
  AlertCircle,
} from "lucide-react";
import { Card, CardHeader } from "@/components/ui/Card";
import { Table, TableHeader, TableRow, TableHead, TableCell } from "@/components/ui/Table";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { fetchReports, generateReport, getReportDownloadUrl, ReportItem } from "@/lib/api";

export default function ReportsPage() {
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [reportTitle, setReportTitle] = useState("");
  const [reportCategory, setReportCategory] = useState<"incident_summary" | "model_audit" | "compliance">("incident_summary");
  const [reportFormat, setReportFormat] = useState<"pdf" | "csv" | "json">("pdf");
  const [auditScope, setAuditScope] = useState("Production Cluster & DMZ Perimeter");

  const loadReports = async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const data = await fetchReports();
      setReports(data);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to load reports archive");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReports();
  }, []);

  const handleGenerate = async () => {
    if (!reportTitle.trim()) {
      setErrorMsg("Please enter a valid report title.");
      return;
    }
    setGenerating(true);
    setErrorMsg(null);
    try {
      const newRep = await generateReport({
        title: reportTitle.trim(),
        category: reportCategory,
        format: reportFormat,
        parameters: {
          scope: auditScope,
          requested_at: new Date().toISOString(),
          compliance_standard: "ISO/IEC 27001",
        },
      });
      setReports((prev) => [newRep, ...prev]);
      setIsModalOpen(false);
      setReportTitle("");
    } catch (err: any) {
      setErrorMsg(err.message || "Report generation failed");
    } finally {
      setGenerating(false);
    }
  };

  const getFormatIcon = (format: string) => {
    switch (format.toLowerCase()) {
      case "pdf":
        return <FileText className="w-3.5 h-3.5 text-[#2563EB]" />;
      case "csv":
        return <FileSpreadsheet className="w-3.5 h-3.5 text-[#16A34A]" />;
      case "json":
        return <FileCode className="w-3.5 h-3.5 text-[#D97706]" />;
      default:
        return <FileText className="w-3.5 h-3.5 text-[#64748B]" />;
    }
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-[#111827] tracking-tight">Security Incident & Audit Reports</h2>
          <p className="text-xs text-[#64748B] mt-0.5">
            Automated compliance audits, executive incident briefings, and verifiable model governance ledgers.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={loadReports}
            disabled={loading}
            className="flex items-center gap-1.5 text-xs"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </Button>
          <Button
            onClick={() => setIsModalOpen(true)}
            className="flex items-center gap-1.5 self-start text-xs font-semibold"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Generate New Report</span>
          </Button>
        </div>
      </div>

      {errorMsg && (
        <div className="p-3 bg-[#FEF2F2] border border-[#FEE2E2] rounded-lg text-xs text-[#DC2626] flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card className="p-4">
          <div className="text-xs text-[#64748B] flex items-center gap-1.5">
            <FileText className="w-3.5 h-3.5 text-[#2563EB]" />
            <span>Total Compiled Reports</span>
          </div>
          <div className="text-2xl font-bold text-[#111827] mt-1 font-mono">{reports.length}</div>
          <div className="text-[11px] text-[#64748B] mt-0.5">Persisted under data/reports/</div>
        </Card>

        <Card className="p-4">
          <div className="text-xs text-[#64748B] flex items-center gap-1.5">
            <ShieldCheck className="w-3.5 h-3.5 text-[#16A34A]" />
            <span>Compliance Integrity</span>
          </div>
          <div className="text-sm font-bold text-[#111827] mt-1 font-mono">100% Verifiable</div>
          <div className="text-[11px] text-[#64748B] mt-0.5">Validation vs Test disaggregated</div>
        </Card>

        <Card className="p-4">
          <div className="text-xs text-[#64748B] flex items-center gap-1.5">
            <HardDrive className="w-3.5 h-3.5 text-[#2563EB]" />
            <span>Supported Formats</span>
          </div>
          <div className="text-sm font-bold text-[#111827] mt-1 font-mono">Adobe PDF &bull; CSV &bull; JSON</div>
          <div className="text-[11px] text-[#64748B] mt-0.5">Executive & technical data ingestion</div>
        </Card>
      </div>

      
      <Card>
        <CardHeader
          title="Generated Reports Archive"
          subtitle="Verifiable evidence documents generated directly from PostgreSQL ledger records"
        />
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Report Title</TableHead>
              <TableHead>Category</TableHead>
              <TableHead>Format</TableHead>
              <TableHead>Date Generated</TableHead>
              <TableHead>File Size</TableHead>
              <TableHead>Status</TableHead>
              <TableHead className="text-right">Actions</TableHead>
            </TableRow>
          </TableHeader>
          <tbody>
            {loading ? (
              <TableRow>
                <TableCell colSpan={7} className="text-center py-8 text-xs text-[#64748B]">
                  Loading reports archive...
                </TableCell>
              </TableRow>
            ) : reports.length === 0 ? (
              <TableRow>
                <TableCell colSpan={7} className="text-center py-8 text-xs text-[#64748B]">
                  No reports compiled yet. Click &quot;Generate New Report&quot; to synthesize a report.
                </TableCell>
              </TableRow>
            ) : (
              reports.map((rep) => (
                <TableRow key={rep.id}>
                  <TableCell className="font-medium text-[#111827]">
                    <div className="flex items-center gap-2">
                      {getFormatIcon(rep.format)}
                      <span className="font-semibold text-xs">{rep.title}</span>
                    </div>
                  </TableCell>
                  <TableCell>
                    <span className="text-xs text-[#64748B] capitalize">
                      {rep.category.replace("_", " ")}
                    </span>
                  </TableCell>
                  <TableCell>
                    <span className="font-mono text-[11px] text-[#64748B] bg-[#F8FAFC] border border-[#E5E7EB] px-2 py-0.5 rounded font-bold uppercase">
                      {rep.format}
                    </span>
                  </TableCell>
                  <TableCell className="font-mono text-xs text-[#64748B]">
                    {new Date(rep.created_at).toLocaleString()}
                  </TableCell>
                  <TableCell className="font-mono text-xs">{rep.file_size_kb} KB</TableCell>
                  <TableCell>
                    <Badge variant="normal" className="text-[10px]">
                      Ready
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right">
                    <a
                      href={getReportDownloadUrl(rep.id)}
                      download
                      className="inline-flex items-center gap-1 text-[11px] h-7 px-2.5 rounded border border-[#E5E7EB] bg-white hover:bg-[#F8FAFC] text-[#111827] font-medium transition-colors"
                    >
                      <Download className="w-3 h-3 text-[#2563EB]" />
                      <span>Download</span>
                    </a>
                  </TableCell>
                </TableRow>
              ))
            )}
          </tbody>
        </Table>
      </Card>

      
      <Modal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        title="Synthesize Security & Compliance Report"
        description="Compile operational telemetry, detection events, SHAP attributions, and disaggregated validation/test evaluations."
        footer={
          <>
            <Button variant="outline" size="sm" onClick={() => setIsModalOpen(false)} disabled={generating}>
              Cancel
            </Button>
            <Button variant="primary" size="sm" onClick={handleGenerate} disabled={generating} className="flex items-center gap-1.5">
              {generating && <RefreshCw className="w-3.5 h-3.5 animate-spin" />}
              <span>Compile &amp; Export</span>
            </Button>
          </>
        }
      >
        <div className="space-y-4 text-xs">
          <Input
            label="Report Title"
            placeholder="e.g. Q4-SOC-Incident-and-Model-Audit"
            value={reportTitle}
            onChange={(e) => setReportTitle(e.target.value)}
          />

          <Select
            label="Report Category"
            value={reportCategory}
            onChange={(e) => setReportCategory(e.target.value as any)}
            options={[
              { value: "incident_summary", label: "Incident Summary (Attacks, Breaches, Alerts Breakdown)" },
              { value: "model_audit", label: "Model Audit (Validation vs Test Metrics, Drift, Latency)" },
              { value: "compliance", label: "Compliance (ISO/IEC 27001 & NIST 800-53 Verification)" },
            ]}
          />

          <Select
            label="Export Format"
            value={reportFormat}
            onChange={(e) => setReportFormat(e.target.value as any)}
            options={[
              { value: "pdf", label: "Adobe PDF (Formal Clean White Enterprise Document)" },
              { value: "csv", label: "Structured CSV (Empirical Metric Ledger)" },
              { value: "json", label: "Machine-Readable JSON Data Dump" },
            ]}
          />

          <Input
            label="Audit Scope / Notes"
            placeholder="e.g. Production Cluster & DMZ Perimeter"
            value={auditScope}
            onChange={(e) => setAuditScope(e.target.value)}
          />
        </div>
      </Modal>
    </div>
  );
}
