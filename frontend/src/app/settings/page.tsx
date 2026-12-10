"use client";

import React, { useState, useEffect } from "react";
import {
  Settings,
  Save,
  CheckCircle2,
  XCircle,
  ShieldAlert,
  Cpu,
  HardDrive,
  Database,
  Bell,
  RefreshCw,
  History,
  Layers,
  Activity,
  Archive,
  Server,
  Radio,
} from "lucide-react";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Alert } from "@/components/ui/Notification";
import {
  fetchSystemSettings,
  updateSystemSettings,
  fetchSystemLogs,
  fetchBigDataStatus,
  triggerHdfsArchive,
  SystemSettings,
  BigDataStatus,
} from "@/lib/api";

export default function SettingsPage() {
  const [ramLimit, setRamLimit] = useState("88.0");
  const [diskQuota, setDiskQuota] = useState("20.0");
  const [minFreeDisk, setMinFreeDisk] = useState("2.0");
  const [accelerator, setAccelerator] = useState("auto");
  const [mpsCacheClearance, setMpsCacheClearance] = useState("enabled");
  const [confidenceThreshold, setConfidenceThreshold] = useState("0.90");
  const [retentionDays, setRetentionDays] = useState("60");
  
  const [databaseUrl, setDatabaseUrl] = useState("postgresql+asyncpg://rajasurendra@localhost:5432/nids_db");
  const [dbConnected, setDbConnected] = useState(true);
  const [environment, setEnvironment] = useState("development");
  const [version, setVersion] = useState("1.0.0");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [alertInfo, setAlertInfo] = useState<{ type: "success" | "danger"; message: string } | null>(null);
  const [recentLogs, setRecentLogs] = useState<any[]>([]);
  const [bigDataStatus, setBigDataStatus] = useState<BigDataStatus | null>(null);
  const [archiving, setArchiving] = useState(false);

  const loadSettings = async () => {
    try {
      setLoading(true);
      const [settingsData, logsData, bigData] = await Promise.all([
        fetchSystemSettings(),
        fetchSystemLogs(5),
        fetchBigDataStatus(),
      ]);

      setRamLimit(String(settingsData.ram_limit_percent));
      setDiskQuota(String(settingsData.storage_quota_gb));
      setMinFreeDisk(String(settingsData.min_free_disk_gb));
      setAccelerator(settingsData.accelerator_device);
      setMpsCacheClearance(settingsData.mps_cache_clearance || "enabled");
      setConfidenceThreshold(String(settingsData.confidence_threshold));
      setRetentionDays(String(settingsData.retention_days));
      setDatabaseUrl(settingsData.database_url);
      setDbConnected(settingsData.database_connected);
      setEnvironment(settingsData.environment);
      setVersion(settingsData.version);

      setRecentLogs(logsData.filter((l: any) => l.component === "system_governance"));
      setBigDataStatus(bigData);
    } catch (err: any) {
      setAlertInfo({ type: "danger", message: err.message || "Failed to load system settings from backend." });
    } finally {
      setLoading(false);
    }
  };

  const handleTriggerArchive = async () => {
    try {
      setArchiving(true);
      const res = await triggerHdfsArchive(parseInt(retentionDays, 10) || 30);
      setAlertInfo({
        type: "success",
        message: `HDFS Tier Compaction Completed: Compacted ${res.compacted_files_count || 0} files to cold archive. Tamper-evident checksum: ${res.archive_checksum_sha256 ? res.archive_checksum_sha256.substring(0, 16) + "..." : "verified"}.`,
      });
      const refreshed = await fetchBigDataStatus();
      setBigDataStatus(refreshed);
    } catch (err: any) {
      setAlertInfo({ type: "danger", message: err.message || "HDFS archive compaction failed." });
    } finally {
      setArchiving(false);
    }
  };

  useEffect(() => {
    loadSettings();
  }, []);

  const handleSave = async () => {
    try {
      setSaving(true);
      setAlertInfo(null);

      const parsedRam = parseFloat(ramLimit);
      const parsedQuota = parseFloat(diskQuota);
      const parsedMinFree = parseFloat(minFreeDisk);
      const parsedConf = parseFloat(confidenceThreshold);
      const parsedRetention = parseInt(retentionDays, 10);

      const updated = await updateSystemSettings({
        ram_limit_percent: isNaN(parsedRam) ? undefined : parsedRam,
        storage_quota_gb: isNaN(parsedQuota) ? undefined : parsedQuota,
        min_free_disk_gb: isNaN(parsedMinFree) ? undefined : parsedMinFree,
        accelerator_device: accelerator,
        mps_cache_clearance: mpsCacheClearance,
        confidence_threshold: isNaN(parsedConf) ? undefined : parsedConf,
        retention_days: isNaN(parsedRetention) ? undefined : parsedRetention,
      });

      setAlertInfo({
        type: "success",
        message: "System resource governor and threat detection policies successfully updated and persisted.",
      });

      const logsData = await fetchSystemLogs(5);
      setRecentLogs(logsData.filter((l: any) => l.component === "system_governance"));
    } catch (err: any) {
      setAlertInfo({
        type: "danger",
        message: err.message || "Failed to persist configuration to server.",
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-[#111827] tracking-tight">System & Governance Settings</h2>
          <p className="text-xs text-[#64748B] mt-0.5">
            Configure host hardware limits, deep learning accelerators, detection thresholds, and storage quotas.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={loadSettings}
            disabled={loading || saving}
            className="flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Reload</span>
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={handleSave}
            disabled={loading || saving}
            className="flex items-center gap-1.5"
          >
            <Save className="w-3.5 h-3.5" />
            <span>{saving ? "Saving..." : "Save Changes"}</span>
          </Button>
        </div>
      </div>

      {alertInfo && (
        <Alert
          type={alertInfo.type}
          title={alertInfo.type === "success" ? "Configuration Updated" : "Update Failed"}
        >
          {alertInfo.message}
        </Alert>
      )}

      
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        
        <Card>
          <CardHeader
            title="Host Memory & Storage Governor"
            subtitle="Tuned for 16 GB unified RAM and 256 GB local SSD"
          />
          <div className="space-y-4">
            <Input
              label="Maximum Host RAM Ceiling (%)"
              value={ramLimit}
              onChange={(e) => setRamLimit(e.target.value)}
              helperText="Training automatically pauses or rejects requests if host memory exceeds this threshold."
            />
            <div className="grid grid-cols-2 gap-3">
              <Input
                label="Storage Quota (GB)"
                value={diskQuota}
                onChange={(e) => setDiskQuota(e.target.value)}
                helperText="Maximum allocation for data/ directory."
              />
              <Input
                label="Safety SSD Free Buffer (GB)"
                value={minFreeDisk}
                onChange={(e) => setMinFreeDisk(e.target.value)}
                helperText="Minimum free disk space required on host."
              />
            </div>
          </div>
        </Card>

        
        <Card>
          <CardHeader
            title="PyTorch Deep Learning Engine"
            subtitle="Hardware-accelerated (CUDA / MPS / Multi-core CPU) execution"
          />
          <div className="space-y-4">
            <Select
              label="Compute Device"
              value={accelerator}
              onChange={(e) => setAccelerator(e.target.value)}
              options={[
                { value: "auto", label: "Auto (Detect NVIDIA CUDA, Apple MPS, or CPU)" },
                { value: "cuda", label: "NVIDIA CUDA GPU (Windows / Linux Target)" },
                { value: "mps", label: "Apple Silicon MPS (macOS GPU Target)" },
                { value: "cpu", label: "Host CPU (Vectorized Multi-thread Fallback)" },
              ]}
              helperText="Auto-detects active accelerator on whatever system the NIDS application is deployed on."
            />
            <Select
              label="Automatic Accelerator Memory Clearance"
              value={mpsCacheClearance}
              onChange={(e) => setMpsCacheClearance(e.target.value)}
              options={[
                { value: "enabled", label: "Enabled — Purge cache immediately after batch" },
                { value: "disabled", label: "Disabled — Keep hot buffers in memory" },
              ]}
              helperText="Reclaims hardware memory after inference runs to avoid background memory spikes."
            />
          </div>
        </Card>

        
        <Card>
          <CardHeader
            title="Intrusion Detection Thresholds"
            subtitle="Automated blocking and alert sensitivity criteria"
          />
          <div className="space-y-4">
            <Input
              label="Attack Confidence Trigger (0.00 - 1.00)"
              value={confidenceThreshold}
              onChange={(e) => setConfidenceThreshold(e.target.value)}
              helperText="Flows classified as malicious with confidence above this value trigger automated alerts."
            />
            <Select
              label="Telemetry Retention Period"
              value={retentionDays}
              onChange={(e) => setRetentionDays(e.target.value)}
              options={[
                { value: "30", label: "30 Days (Conserve SSD Space)" },
                { value: "60", label: "60 Days (Recommended)" },
                { value: "90", label: "90 Days (Enterprise Audit Compliance)" },
              ]}
            />
          </div>
        </Card>

        
        <Card>
          <CardHeader
            title="PostgreSQL Database Connection"
            subtitle={`Active connection to PostgreSQL 15 (${environment} v${version})`}
          />
          <div className="space-y-4">
            <Input
              label="Primary Database URL"
              value={databaseUrl}
              disabled
              helperText="Managed via environment variable DATABASE_URL."
            />
            <div className="p-3 bg-[#F8FAFC] border border-[#E5E7EB] rounded text-xs text-[#64748B] flex items-center justify-between">
              <div className="flex items-center gap-2">
                {dbConnected ? (
                  <>
                    <CheckCircle2 className="w-4 h-4 text-[#16A34A]" />
                    <span className="font-medium text-[#111827]">PostgreSQL 15 Connected & Healthy</span>
                  </>
                ) : (
                  <>
                    <XCircle className="w-4 h-4 text-[#DC2626]" />
                    <span className="font-medium text-[#DC2626]">PostgreSQL Disconnected</span>
                  </>
                )}
              </div>
              <Badge variant={dbConnected ? "normal" : "attack"}>Port 5432</Badge>
            </div>
          </div>
        </Card>

        
        <Card>
          <CardHeader
            title="Big Data Stream Engine (Kafka & Spark)"
            subtitle="Real-time message ingestion and micro-batch structured streaming"
          />
          <div className="space-y-4">
            <div className="p-3 bg-[#F8FAFC] border border-[#E5E7EB] rounded text-xs space-y-2">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Radio className="w-4 h-4 text-[#2563EB]" />
                  <span className="font-bold text-[#111827]">Apache Kafka Producer/Consumer</span>
                </div>
                <Badge variant="normal">{bigDataStatus?.kafka.mode || "ARM64 In-Memory Buffer"}</Badge>
              </div>
              <div className="grid grid-cols-2 gap-2 text-[11px] text-[#64748B] pt-1">
                <div>
                  <span>Broker: </span>
                  <strong className="text-[#111827] font-mono">{bigDataStatus?.kafka.broker || "localhost:9092"}</strong>
                </div>
                <div>
                  <span>Published Flows: </span>
                  <strong className="text-[#2563EB] font-mono">{bigDataStatus?.kafka.total_published ?? 0}</strong>
                </div>
                <div>
                  <span>Buffer Depth: </span>
                  <strong className="text-[#111827] font-mono">{bigDataStatus?.kafka.buffer_depth ?? 0}</strong>
                </div>
                <div>
                  <span>Dead Letter Queue (DLQ): </span>
                  <strong className={`font-mono ${(bigDataStatus?.kafka.total_dlq ?? 0) > 0 ? "text-[#DC2626]" : "text-[#16A34A]"}`}>
                    {bigDataStatus?.kafka.total_dlq ?? 0}
                  </strong>
                </div>
              </div>
            </div>

            <div className="p-3 bg-[#F8FAFC] border border-[#E5E7EB] rounded text-xs space-y-2">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Cpu className="w-4 h-4 text-[#2563EB]" />
                  <span className="font-bold text-[#111827]">Apache Spark Structured Streaming</span>
                </div>
                <Badge variant="normal">local[*] ARM64</Badge>
              </div>
              <div className="grid grid-cols-2 gap-2 text-[11px] text-[#64748B] pt-1">
                <div>
                  <span>Engine Mode: </span>
                  <strong className="text-[#111827] font-mono">Single-Node ARM64</strong>
                </div>
                <div>
                  <span>Micro-Batch Window: </span>
                  <strong className="text-[#2563EB] font-mono">{bigDataStatus?.spark.micro_batch_window_sec ?? 5.0}s</strong>
                </div>
                <div>
                  <span>Transformed Batches: </span>
                  <strong className="text-[#111827] font-mono">{bigDataStatus?.spark.total_transformed ?? 0}</strong>
                </div>
                <div>
                  <span>Stream Inferred Flows: </span>
                  <strong className="text-[#16A34A] font-mono">{bigDataStatus?.spark.total_inferred ?? 0}</strong>
                </div>
              </div>
            </div>

            <p className="text-[11px] text-[#94A3B8] italic">
              * Note: Local single-node mode active. Distributed Spark/Kafka execution requires external multi-node cluster.
            </p>
          </div>
        </Card>

        
        <Card>
          <CardHeader
            title="HDFS-Compatible Tiered Data Lake"
            subtitle="Tiered storage architecture: Raw (JSONL) → Processed (Parquet) → Archive (TAR+SHA256)"
          />
          <div className="space-y-4">
            <div className="grid grid-cols-3 gap-2">
              <div className="p-2.5 bg-[#F8FAFC] border border-[#E5E7EB] rounded text-xs">
                <span className="text-[10px] text-[#64748B] uppercase font-bold block">Raw Tier (Gzip)</span>
                <span className="text-sm font-bold text-[#111827] font-mono">
                  {bigDataStatus?.hdfs.tiers.raw.file_count ?? 0} files
                </span>
                <span className="text-[10px] text-[#64748B] block mt-0.5">
                  {((bigDataStatus?.hdfs.tiers.raw.size_mb ?? 0)).toFixed(2)} MB
                </span>
              </div>
              <div className="p-2.5 bg-[#F8FAFC] border border-[#E5E7EB] rounded text-xs">
                <span className="text-[10px] text-[#64748B] uppercase font-bold block">Processed (Parquet)</span>
                <span className="text-sm font-bold text-[#2563EB] font-mono">
                  {bigDataStatus?.hdfs.tiers.processed.file_count ?? 0} files
                </span>
                <span className="text-[10px] text-[#64748B] block mt-0.5">
                  {((bigDataStatus?.hdfs.tiers.processed.size_mb ?? 0)).toFixed(2)} MB
                </span>
              </div>
              <div className="p-2.5 bg-[#F8FAFC] border border-[#E5E7EB] rounded text-xs">
                <span className="text-[10px] text-[#64748B] uppercase font-bold block">Archive (Cold)</span>
                <span className="text-sm font-bold text-[#16A34A] font-mono">
                  {bigDataStatus?.hdfs.tiers.archive.file_count ?? 0} files
                </span>
                <span className="text-[10px] text-[#64748B] block mt-0.5">
                  {((bigDataStatus?.hdfs.tiers.archive.size_mb ?? 0)).toFixed(2)} MB
                </span>
              </div>
            </div>

            <div className="p-3 bg-[#F8FAFC] border border-[#E5E7EB] rounded text-xs flex items-center justify-between">
              <div>
                <span className="font-semibold text-[#111827]">Lake Root: </span>
                <span className="font-mono text-[#64748B]">{bigDataStatus?.hdfs.root_path || "data/hdfs"}</span>
              </div>
              <Badge variant="normal">
                {bigDataStatus?.hdfs.quota_usage_percent?.toFixed(1) || "0.0"}% Quota Used
              </Badge>
            </div>

            <Button
              variant="outline"
              size="sm"
              onClick={handleTriggerArchive}
              disabled={archiving}
              className="w-full flex items-center justify-center gap-2 h-9 text-xs"
            >
              <Archive className={`w-3.5 h-3.5 ${archiving ? "animate-spin" : ""}`} />
              <span>{archiving ? "Compacting Cold Tier..." : "Compact Aged Parquet to Cold Archive (SHA-256)"}</span>
            </Button>
          </div>
        </Card>
      </div>

      
      {recentLogs.length > 0 && (
        <Card>
          <CardHeader
            title="Governance Audit Trail"
            subtitle="Recent configuration adjustments and policy changes recorded in database"
          />
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-[#E5E7EB] bg-[#F8FAFC] text-[#64748B]">
                  <th className="py-2.5 px-3 font-semibold">Timestamp</th>
                  <th className="py-2.5 px-3 font-semibold">Component</th>
                  <th className="py-2.5 px-3 font-semibold">Description</th>
                  <th className="py-2.5 px-3 font-semibold">Updated Values</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E5E7EB]">
                {recentLogs.map((log) => (
                  <tr key={log.id} className="hover:bg-[#F8FAFC]/50 transition-colors">
                    <td className="py-2 px-3 text-[#64748B] font-mono text-[11px]">
                      {new Date(log.timestamp).toLocaleString()}
                    </td>
                    <td className="py-2 px-3">
                      <Badge variant="normal">{log.component}</Badge>
                    </td>
                    <td className="py-2 px-3 text-[#111827]">{log.message}</td>
                    <td className="py-2 px-3 text-[#64748B] font-mono text-[11px]">
                      {log.context ? JSON.stringify(log.context) : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
