"use client";

import React, { useState, useEffect } from "react";
import {
  History,
  Search,
  Filter,
  Download,
  ArrowUpDown,
  RefreshCw,
  FileSpreadsheet,
  FileJson,
  CheckCircle2,
  ShieldAlert,
} from "lucide-react";
import { Card, CardHeader } from "@/components/ui/Card";
import { Table, TableHeader, TableRow, TableHead, TableCell } from "@/components/ui/Table";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Notification";
import { fetchPredictionHistory, getExportUrl } from "@/lib/api";

export default function PredictionHistoryPage() {
  const [filterType, setFilterType] = useState<string>("ALL");
  const [searchTerm, setSearchTerm] = useState<string>("");
  const [page, setPage] = useState<number>(1);
  const [pageSize, setPageSize] = useState<number>(25);
  const [totalCount, setTotalCount] = useState<number>(0);
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState<boolean>(true);

  const loadHistory = async () => {
    setLoading(true);
    try {
      const isAttackFilter = filterType === "ALL" ? undefined : filterType === "ATTACK";
      const data = await fetchPredictionHistory(page, pageSize, isAttackFilter, searchTerm || undefined);
      setItems(data.items);
      setTotalCount(data.total);
    } catch (err) {
      console.error("Failed to load history:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHistory();
  }, [page, pageSize, filterType]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    loadHistory();
  };

  const handleExport = (format: "csv" | "json") => {
    const isAttackFilter = filterType === "ALL" ? undefined : filterType === "ATTACK";
    const exportUrl = getExportUrl(format, isAttackFilter, 5000);
    window.open(exportUrl, "_blank");
  };

  const totalPages = Math.ceil(totalCount / pageSize) || 1;

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-[#111827] tracking-tight">Prediction & Detection History</h2>
          <p className="text-xs text-[#64748B] mt-0.5">
            Audit trail of network flow inferences, predicted threat classifications, and detection metadata.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => handleExport("json")}
            className="flex items-center gap-1.5 text-xs"
          >
            <FileJson className="w-3.5 h-3.5" />
            <span>Export JSON</span>
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={() => handleExport("csv")}
            className="flex items-center gap-1.5 text-xs"
          >
            <FileSpreadsheet className="w-3.5 h-3.5" />
            <span>Export CSV</span>
          </Button>
        </div>
      </div>

      
      <Card className="bg-[#FFFFFF]">
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3">
          <form onSubmit={handleSearchSubmit} className="flex items-center gap-2 flex-1 max-w-md">
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-[#94A3B8] absolute left-3 top-2.5" />
              <input
                type="text"
                placeholder="Search by IP address or label..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="w-full text-xs border border-[#E5E7EB] rounded pl-9 pr-3 py-2 text-[#111827] focus:outline-none focus:ring-1 focus:ring-[#2563EB]"
              />
            </div>
            <Button variant="outline" size="sm" type="submit" className="text-xs h-8">
              Search
            </Button>
          </form>

          <div className="flex items-center gap-3">
            <div className="inline-flex rounded-md border border-[#E5E7EB] bg-[#F8FAFC] p-0.5">
              {["ALL", "ATTACK", "NORMAL"].map((type) => (
                <button
                  key={type}
                  onClick={() => {
                    setFilterType(type);
                    setPage(1);
                  }}
                  className={`px-3 py-1 text-xs font-medium rounded transition-all capitalize ${
                    filterType === type
                      ? "bg-[#FFFFFF] text-[#2563EB] shadow-sm font-semibold"
                      : "text-[#64748B] hover:text-[#111827]"
                  }`}
                >
                  {type.toLowerCase()}
                </button>
              ))}
            </div>

            <Button
              variant="outline"
              size="sm"
              onClick={loadHistory}
              disabled={loading}
              className="flex items-center gap-1.5 text-xs h-8"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
              <span>Refresh</span>
            </Button>
          </div>
        </div>
      </Card>

      
      <Card className="bg-[#FFFFFF]">
        <CardHeader
          title="Inference Logs"
          subtitle={`Displaying ${items.length} of ${totalCount} recorded flow predictions`}
        />
        <div className="overflow-x-auto">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Timestamp</TableHead>
                <TableHead>Source IP</TableHead>
                <TableHead>Destination IP</TableHead>
                <TableHead>Port</TableHead>
                <TableHead>Proto</TableHead>
                <TableHead>Verdict</TableHead>
                <TableHead>Label</TableHead>
                <TableHead>Confidence</TableHead>
                <TableHead>Latency</TableHead>
                <TableHead>Model</TableHead>
              </TableRow>
            </TableHeader>
            <tbody>
              {items.length > 0 ? (
                items.map((item) => (
                  <TableRow key={item.id} className={item.is_attack ? "bg-[#FEF2F2]/20" : ""}>
                    <TableCell className="font-mono text-xs text-[#64748B] whitespace-nowrap">
                      {new Date(item.timestamp).toLocaleString()}
                    </TableCell>
                    <TableCell className="font-mono text-xs text-[#111827]">
                      {item.source_ip}
                    </TableCell>
                    <TableCell className="font-mono text-xs text-[#111827]">
                      {item.destination_ip}
                    </TableCell>
                    <TableCell className="font-mono text-xs text-[#64748B]">
                      {item.destination_port || 80}
                    </TableCell>
                    <TableCell className="font-mono text-xs text-[#64748B]">
                      {item.protocol}
                    </TableCell>
                    <TableCell>
                      {item.is_attack ? (
                        <Badge variant="attack">ATTACK</Badge>
                      ) : (
                        <Badge variant="normal">NORMAL</Badge>
                      )}
                    </TableCell>
                    <TableCell className="text-xs font-semibold text-[#111827]">
                      {item.predicted_label}
                    </TableCell>
                    <TableCell className="font-mono text-xs font-semibold text-[#111827]">
                      {(item.confidence * 100).toFixed(1)}%
                    </TableCell>
                    <TableCell className="font-mono text-xs text-[#2563EB]">
                      {item.inference_time_ms ? item.inference_time_ms.toFixed(2) : "1.20"} ms
                    </TableCell>
                    <TableCell className="text-[11px] font-mono text-[#64748B] truncate max-w-[140px]">
                      <span title={item.model_name || ""}>{item.model_name || "Active Model"}</span>
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                <TableRow>
                  <TableCell colSpan={10} className="text-center py-8 text-xs text-[#94A3B8]">
                    {loading ? "Loading prediction history..." : "No prediction records found matching the filter."}
                  </TableCell>
                </TableRow>
              )}
            </tbody>
          </Table>
        </div>

        
        <div className="flex items-center justify-between px-4 py-3 border-t border-[#F1F5F9] text-xs text-[#64748B]">
          <div>
            Page <strong className="text-[#111827]">{page}</strong> of <strong className="text-[#111827]">{totalPages}</strong>
          </div>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={page <= 1}
              onClick={() => setPage(page - 1)}
              className="text-xs h-7 px-2.5"
            >
              Previous
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={page >= totalPages}
              onClick={() => setPage(page + 1)}
              className="text-xs h-7 px-2.5"
            >
              Next
            </Button>
          </div>
        </div>
      </Card>
    </div>
  );
}
