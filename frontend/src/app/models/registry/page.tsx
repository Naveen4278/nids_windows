"use client";

import React, { useState, useEffect } from "react";
import {
  BookOpen,
  HardDrive,
  RefreshCw,
  CheckCircle2,
  ShieldCheck,
  ShieldAlert,
  Copy,
  Check,
  Cpu,
} from "lucide-react";
import { Card, CardHeader } from "@/components/ui/Card";
import { Table, TableHeader, TableRow, TableHead, TableCell } from "@/components/ui/Table";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Notification";
import { fetchModels, activateSelectedModel } from "@/lib/api";

interface FlattenedVersion {
  modelId: string;
  versionId: string;
  name: string;
  architecture: string;
  framework: string;
  versionString: string;
  status: string;
  artifactPath: string;
  sha256: string | null;
  fileSizeMb: number;
  accuracy: number;
  precision: number;
  recall: number;
  f1: number;
  latencyMs: number;
  createdAt: string;
}

export default function ModelRegistryPage() {
  const [versions, setVersions] = useState<FlattenedVersion[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [activatingId, setActivatingId] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [alert, setAlert] = useState<{ type: "success" | "warning" | "danger"; message: string } | null>(null);

  const loadData = async () => {
    setLoading(true);
    try {
      const modelsData = await fetchModels();
      const flat: FlattenedVersion[] = [];
      for (const m of modelsData) {
        for (const v of m.versions || []) {
          flat.push({
            modelId: m.id,
            versionId: v.id,
            name: m.name,
            architecture: m.architecture,
            framework: m.framework,
            versionString: v.version_string,
            status: v.status,
            artifactPath: v.artifact_path,
            sha256: v.sha256_checksum,
            fileSizeMb: v.file_size_mb || 0,
            accuracy: v.metrics?.accuracy ?? 0,
            precision: v.metrics?.precision ?? 0,
            recall: v.metrics?.recall ?? 0,
            f1: v.metrics?.f1_score ?? 0,
            latencyMs: v.metrics?.latency_ms ?? 0,
            createdAt: v.created_at,
          });
        }
      }
      setVersions(flat);
    } catch (err: any) {
      setAlert({
        type: "danger",
        message: err.message || "Failed to load model registry.",
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleActivate = async (item: FlattenedVersion) => {
    setActivatingId(item.versionId);
    try {
      await activateSelectedModel({
        model_version_id: item.versionId,
        environment: "production",
        policy: "manual",
        reason: `Manually promoted from Model Registry (${item.name} ${item.versionString})`,
      });
      setAlert({
        type: "success",
        message: `Successfully promoted ${item.name} (${item.versionString}) to active production detector.`,
      });
      await loadData();
    } catch (err: any) {
      setAlert({
        type: "danger",
        message: err.message || "Failed to activate model.",
      });
    } finally {
      setActivatingId(null);
    }
  };

  const copyPath = (text: string, id: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const activeVersion = versions.find((v) => v.status === "active");
  const totalStorageMb = versions.reduce((sum, v) => sum + v.fileSizeMb, 0);

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-[#111827] tracking-tight">Model Registry & Versioning</h2>
          <p className="text-xs text-[#64748B] mt-0.5">
            Audit trail of trained intrusion detection weights, PyTorch state dicts, and production deployment history.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {activeVersion && (
            <Badge variant="normal" className="flex items-center gap-1">
              <ShieldCheck className="w-3 h-3" />
              <span>Active: {activeVersion.name} ({activeVersion.versionString})</span>
            </Badge>
          )}
          <Button
            variant="outline"
            size="sm"
            onClick={loadData}
            disabled={loading}
            className="flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </Button>
        </div>
      </div>

      {alert && (
        <Alert
          type={alert.type}
          title={alert.type === "success" ? "Action Completed" : "Notification"}
          onClose={() => setAlert(null)}
        >
          {alert.message}
        </Alert>
      )}

      
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card className="bg-[#FFFFFF]">
          <span className="text-[10px] text-[#64748B] uppercase font-bold tracking-wider">
            Total Model Versions
          </span>
          <div className="text-xl font-bold text-[#111827] mt-1">{versions.length}</div>
          <span className="text-[11px] text-[#64748B]">Across classical & deep architectures</span>
        </Card>
        <Card className="bg-[#FFFFFF]">
          <span className="text-[10px] text-[#64748B] uppercase font-bold tracking-wider">
            Active Serving Model
          </span>
          <div className="text-xl font-bold text-[#16A34A] mt-1">
            {activeVersion ? activeVersion.name : "None"}
          </div>
          <span className="text-[11px] text-[#64748B]">
            {activeVersion ? `${activeVersion.architecture} • ${activeVersion.latencyMs.toFixed(2)} ms` : "No detector promoted"}
          </span>
        </Card>
        <Card className="bg-[#FFFFFF]">
          <span className="text-[10px] text-[#64748B] uppercase font-bold tracking-wider">
            Total Checkpoint Storage
          </span>
          <div className="text-xl font-bold text-[#2563EB] mt-1">
            {totalStorageMb.toFixed(2)} MB
          </div>
          <span className="text-[11px] text-[#64748B]">Safely bounded within local 20 GB quota</span>
        </Card>
      </div>

      
      <Card>
        <CardHeader
          title="Model Version Artifacts"
          subtitle="Stored locally in data/models/ and data/checkpoints/ with verifiable checksums"
        />
        <div className="overflow-x-auto">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Model Name & Version</TableHead>
                <TableHead>Architecture</TableHead>
                <TableHead>Framework</TableHead>
                <TableHead>Accuracy</TableHead>
                <TableHead>F1-Score</TableHead>
                <TableHead>Size</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Artifact & Checksum</TableHead>
                <TableHead>Action</TableHead>
              </TableRow>
            </TableHeader>
            <tbody>
              {versions.length > 0 ? (
                versions.map((v) => {
                  const isActive = v.status === "active";
                  return (
                    <TableRow key={v.versionId} className={isActive ? "bg-[#EFF6FF]/20" : ""}>
                      <TableCell>
                        <div className="font-semibold text-xs text-[#111827] flex items-center gap-1.5">
                          {v.name}
                          {isActive && <Badge variant="active" className="text-[10px] py-0 px-1">ACTIVE</Badge>}
                        </div>
                        <span className="text-[11px] text-[#64748B] font-mono">
                          {v.versionString} • {new Date(v.createdAt).toLocaleDateString()}
                        </span>
                      </TableCell>
                      <TableCell>
                        <span className="text-xs text-[#111827]">{v.architecture}</span>
                      </TableCell>
                      <TableCell>
                        <Badge variant="neutral" className="font-mono text-[10px]">
                          {v.framework}
                        </Badge>
                      </TableCell>
                      <TableCell className="font-mono text-xs font-semibold text-[#111827]">
                        {(v.accuracy * 100).toFixed(1)}%
                      </TableCell>
                      <TableCell className="font-mono text-xs font-semibold text-[#2563EB]">
                        {(v.f1 * 100).toFixed(1)}%
                      </TableCell>
                      <TableCell className="font-mono text-xs text-[#64748B]">
                        {v.fileSizeMb.toFixed(2)} MB
                      </TableCell>
                      <TableCell>
                        {isActive ? (
                          <Badge variant="normal">Active</Badge>
                        ) : v.status === "archived" ? (
                          <Badge variant="neutral">Archived</Badge>
                        ) : (
                          <Badge variant="info">Candidate</Badge>
                        )}
                      </TableCell>
                      <TableCell className="max-w-xs">
                        <div className="flex items-center gap-1.5">
                          <span
                            className="font-mono text-[11px] text-[#64748B] truncate"
                            title={v.artifactPath}
                          >
                            {v.artifactPath.split("/").pop()}
                          </span>
                          <button
                            onClick={() => copyPath(v.artifactPath, v.versionId)}
                            className="text-[#94A3B8] hover:text-[#111827] transition-colors"
                            title="Copy path"
                          >
                            {copiedId === v.versionId ? (
                              <Check className="w-3 h-3 text-[#16A34A]" />
                            ) : (
                              <Copy className="w-3 h-3" />
                            )}
                          </button>
                        </div>
                        {v.sha256 && (
                          <span className="font-mono text-[10px] text-[#94A3B8] block truncate">
                            SHA: {v.sha256.slice(0, 16)}…
                          </span>
                        )}
                      </TableCell>
                      <TableCell>
                        {isActive ? (
                          <span className="text-xs text-[#16A34A] font-medium flex items-center gap-1">
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            Production
                          </span>
                        ) : (
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => handleActivate(v)}
                            disabled={activatingId === v.versionId}
                            className="text-xs h-7 px-2.5"
                          >
                            {activatingId === v.versionId ? "Activating..." : "Promote"}
                          </Button>
                        )}
                      </TableCell>
                    </TableRow>
                  );
                })
              ) : (
                <TableRow>
                  <TableCell colSpan={9} className="text-center py-8 text-xs text-[#94A3B8]">
                    {loading ? "Loading registered models..." : "No models registered in the database."}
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
