"use client";

import React, { useState, useEffect, useRef } from "react";
import {
  ShieldAlert,
  ShieldCheck,
  Zap,
  Play,
  Square,
  Upload,
  RefreshCw,
  Sliders,
  CheckCircle2,
  AlertTriangle,
  ArrowRight,
  Activity,
  FileSpreadsheet,
  Terminal,
  Clock,
  Radio,
} from "lucide-react";
import { Card, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Input } from "@/components/ui/Input";
import { Alert } from "@/components/ui/Notification";
import { Table, TableHeader, TableRow, TableHead, TableCell } from "@/components/ui/Table";
import {
  predictFlow,
  predictBatchCsv,
  fetchDetectionEvents,
  fetchStreamStatus,
  startTrafficSimulator,
  stopTrafficSimulator,
  FlowPredictionResult,
  BatchCsvResult,
  StreamStatusResult,
} from "@/lib/api";

export default function IntrusionDetectionPage() {
  const [srcIp, setSrcIp] = useState("192.168.1.105");
  const [dstIp, setDstIp] = useState("10.0.0.1");
  const [dstPort, setDstPort] = useState(80);
  const [srcPort, setSrcPort] = useState(49152);
  const [protocol, setProtocol] = useState("TCP");
  const [flowDuration, setFlowDuration] = useState("1.5");
  const [packetLength, setPacketLength] = useState("512");
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [currentResult, setCurrentResult] = useState<FlowPredictionResult | null>(null);

  const [batchFile, setBatchFile] = useState<File | null>(null);
  const [batchLoading, setBatchLoading] = useState(false);
  const [batchResult, setBatchResult] = useState<BatchCsvResult | null>(null);

  const [liveEvents, setLiveEvents] = useState<any[]>([]);
  const [streamStatus, setStreamStatus] = useState<StreamStatusResult | null>(null);
  const [autoRefreshFeed, setAutoRefreshFeed] = useState(true);

  const [simRate, setSimRate] = useState(5);
  const [simAttackRatio, setSimAttackRatio] = useState(0.25);
  const [simMode, setSimMode] = useState("mixed");
  const [simLoading, setSimLoading] = useState(false);

  const [alert, setAlert] = useState<{ type: "success" | "warning" | "danger" | "info"; message: string } | null>(null);

  const eventSourceRef = useRef<EventSource | null>(null);

  const loadData = async () => {
    try {
      const [eventsRes, statusRes] = await Promise.all([
        fetchDetectionEvents(20),
        fetchStreamStatus(),
      ]);
      setLiveEvents(eventsRes);
      setStreamStatus(statusRes);
    } catch (e: any) {
      console.error("Polling error:", e);
    }
  };

  useEffect(() => {
    loadData();
    const interval = setInterval(() => {
      if (autoRefreshFeed) {
        loadData();
      }
    }, 2000);
    return () => clearInterval(interval);
  }, [autoRefreshFeed]);

  useEffect(() => {
    const sseUrl = "http://localhost:8080/api/v1/detection/stream/live";
    try {
      const es = new EventSource(sseUrl);
      eventSourceRef.current = es;

      es.onmessage = (e) => {
        try {
          const parsed = JSON.parse(e.data);
          if (parsed && parsed.source_ip) {
            setLiveEvents((prev) => [
              {
                id: parsed.detection_event_id || `ev-${Date.now()}`,
                timestamp: parsed.timestamp || new Date().toISOString(),
                source_ip: parsed.source_ip,
                destination_ip: parsed.destination_ip,
                source_port: parsed.source_port,
                destination_port: parsed.destination_port,
                protocol: parsed.protocol,
                is_attack: parsed.is_attack,
                prediction_label: parsed.prediction_label,
                attack_category: parsed.attack_category,
                confidence: parsed.confidence,
                inference_latency_ms: parsed.inference_latency_ms,
                model_version: parsed.version_string || "Active Detector",
              },
              ...prev.slice(0, 40),
            ]);
          }
        } catch (err) {
          console.error("SSE parse error", err);
        }
      };

      return () => {
        es.close();
      };
    } catch (err) {
      console.log("SSE connect skipped in local env");
    }
  }, []);

  const handleSinglePredict = async () => {
    setIsEvaluating(true);
    try {
      const res = await predictFlow({
        source_ip: srcIp,
        destination_ip: dstIp,
        source_port: Number(srcPort),
        destination_port: Number(dstPort),
        protocol,
        flow_duration: Number(flowDuration),
        packet_length: Number(packetLength),
      });
      setCurrentResult(res);
      setLiveEvents((prev) => [
        {
          id: res.detection_event_id || res.prediction_id,
          timestamp: res.timestamp,
          source_ip: res.source_ip,
          destination_ip: res.destination_ip,
          source_port: res.source_port,
          destination_port: res.destination_port,
          protocol: res.protocol,
          is_attack: res.is_attack,
          prediction_label: res.prediction_label,
          attack_category: res.attack_category,
          confidence: res.confidence,
          inference_latency_ms: res.inference_latency_ms,
          model_version: `${res.model_name} (${res.version_string})`,
        },
        ...prev.slice(0, 40),
      ]);
    } catch (err: any) {
      setAlert({
        type: "danger",
        message: err.message || "Single flow prediction failed.",
      });
    } finally {
      setIsEvaluating(false);
    }
  };

  const applyPreset = (preset: {
    src: string;
    dst: string;
    dstPort: number;
    proto: string;
    len: number;
    dur: number;
  }) => {
    setSrcIp(preset.src);
    setDstIp(preset.dst);
    setDstPort(preset.dstPort);
    setProtocol(preset.proto);
    setPacketLength(preset.len.toString());
    setFlowDuration(preset.dur.toString());
  };

  const handleBatchUpload = async () => {
    if (!batchFile) return;
    setBatchLoading(true);
    try {
      const res = await predictBatchCsv(batchFile);
      setBatchResult(res);
      setAlert({
        type: "success",
        message: `Batch analysis completed: ${res.total_samples} flows inspected, ${res.attack_samples} intrusions detected.`,
      });
      await loadData();
    } catch (err: any) {
      setAlert({
        type: "danger",
        message: err.message || "Batch CSV analysis failed.",
      });
    } finally {
      setBatchLoading(false);
    }
  };

  const handleToggleSimulator = async () => {
    setSimLoading(true);
    try {
      if (streamStatus?.simulator.is_running) {
        const res = await stopTrafficSimulator();
        setAlert({
          type: "info",
          message: "Demonstration Traffic Simulator stopped.",
        });
      } else {
        const res = await startTrafficSimulator(simRate, simAttackRatio, simMode);
        setAlert({
          type: "success",
          message: `Demonstration Traffic Simulator started (${simRate} flows/sec). Synthetic demonstration flows streaming into queue.`,
        });
      }
      await loadData();
    } catch (err: any) {
      setAlert({
        type: "danger",
        message: err.message || "Simulator toggle failed.",
      });
    } finally {
      setSimLoading(false);
    }
  };

  const isSimRunning = streamStatus?.simulator.is_running ?? false;

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-[#111827] tracking-tight">Intrusion Detection Engine</h2>
          <p className="text-xs text-[#64748B] mt-0.5">
            Real-time packet flow inspection, chunked batch CSV inference, and local streaming event queue.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="normal" className="flex items-center gap-1.5 py-1 px-2.5">
            <span className="w-2 h-2 rounded-full bg-[#16A34A] animate-pulse" />
            <span className="font-semibold text-xs">Active Detector Serving</span>
          </Badge>
          <Badge variant="normal" className="text-xs">
            Kafka / HDFS Replicated
          </Badge>
          <Button
            variant="outline"
            size="sm"
            onClick={loadData}
            className="flex items-center gap-1.5"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Refresh</span>
          </Button>
        </div>
      </div>

      {alert && (
        <Alert type={alert.type} onClose={() => setAlert(null)}>
          {alert.message}
        </Alert>
      )}

      
      <div className="p-3.5 bg-[#F8FAFC] border border-[#E5E7EB] rounded-lg flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
        <div className="flex items-center gap-2.5">
          <Activity className="w-4 h-4 text-[#2563EB] shrink-0" />
          <div>
            <span className="font-bold text-[#111827]">Demonstration Mode Disclaimer:</span>{" "}
            <span className="text-[#64748B]">
              Simulated demonstration traffic is strictly synthetic. Passive monitoring only — connections are never automatically blocked.
            </span>
          </div>
        </div>
        <div className="flex items-center gap-3 font-mono text-[11px] text-[#64748B] shrink-0">
          <span>Queue Depth: <strong className="text-[#111827]">{streamStatus?.queue_depth ?? 0}</strong></span>
          <span>Throughput: <strong className="text-[#2563EB]">{streamStatus?.throughput_flows_per_sec ?? 0} fps</strong></span>
        </div>
      </div>

      
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs font-semibold text-[#64748B] mr-1">Simulated Flow Presets:</span>
        <Button
          variant="outline"
          size="sm"
          onClick={() =>
            applyPreset({
              src: "198.51.100.42",
              dst: "10.0.0.1",
              dstPort: 80,
              proto: "TCP",
              len: 64,
              dur: 45.0,
            })
          }
          className="text-xs h-7"
        >
          HTTP Slowloris (DoS)
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={() =>
            applyPreset({
              src: "203.0.113.15",
              dst: "10.0.0.1",
              dstPort: 22,
              proto: "TCP",
              len: 256,
              dur: 0.15,
            })
          }
          className="text-xs h-7"
        >
          SSH Brute Force
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={() =>
            applyPreset({
              src: "192.0.2.77",
              dst: "10.0.0.1",
              dstPort: 1433,
              proto: "TCP",
              len: 44,
              dur: 0.005,
            })
          }
          className="text-xs h-7"
        >
          MSSQL Port Scan
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={() =>
            applyPreset({
              src: "198.18.5.12",
              dst: "10.0.0.1",
              dstPort: 53,
              proto: "UDP",
              len: 1400,
              dur: 0.05,
            })
          }
          className="text-xs h-7"
        >
          DNS Amplification
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={() =>
            applyPreset({
              src: "192.168.1.105",
              dst: "10.0.0.1",
              dstPort: 443,
              proto: "TCP",
              len: 1420,
              dur: 0.85,
            })
          }
          className="text-xs h-7"
        >
          Normal HTTPS Web
        </Button>
      </div>

      
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        <div className="lg:col-span-2 space-y-6">
          <Card className="bg-[#FFFFFF]">
            <CardHeader
              title="Single Network-Flow Inspector"
              subtitle="Submit IP 5-tuple parameters into the active production model for line-rate verdict"
            />
            <div className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <Input
                  label="Source IP Address"
                  value={srcIp}
                  onChange={(e) => setSrcIp(e.target.value)}
                />
                <Input
                  label="Destination IP Address"
                  value={dstIp}
                  onChange={(e) => setDstIp(e.target.value)}
                />
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                <Input
                  label="Source Port"
                  type="number"
                  value={srcPort}
                  onChange={(e) => setSrcPort(Number(e.target.value))}
                />
                <Input
                  label="Dest Port"
                  type="number"
                  value={dstPort}
                  onChange={(e) => setDstPort(Number(e.target.value))}
                />
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-[#111827]">Protocol</label>
                  <select
                    value={protocol}
                    onChange={(e) => setProtocol(e.target.value)}
                    className="w-full text-xs border border-[#E5E7EB] rounded bg-[#FFFFFF] px-2.5 py-2 text-[#111827] focus:outline-none focus:ring-1 focus:ring-[#2563EB]"
                  >
                    <option value="TCP">TCP</option>
                    <option value="UDP">UDP</option>
                    <option value="ICMP">ICMP</option>
                  </select>
                </div>
                <Input
                  label="Packet Length (B)"
                  type="number"
                  value={packetLength}
                  onChange={(e) => setPacketLength(e.target.value)}
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <Input
                  label="Flow Duration (s)"
                  type="number"
                  step="0.01"
                  value={flowDuration}
                  onChange={(e) => setFlowDuration(e.target.value)}
                />
                <div className="flex items-end">
                  <Button
                    variant="primary"
                    onClick={handleSinglePredict}
                    disabled={isEvaluating}
                    className="w-full flex items-center justify-center gap-2 h-9"
                  >
                    <Zap className="w-4 h-4" />
                    <span>{isEvaluating ? "Classifying Flow..." : "Run Real-Time Detection"}</span>
                  </Button>
                </div>
              </div>
            </div>
          </Card>

          
          <Card className="bg-[#FFFFFF]">
            <CardHeader
              title="Batch CSV Network-Flow Inspector"
              subtitle="Upload capture files (.csv) for chunk-based multi-threaded intrusion analysis"
            />
            <div className="space-y-4">
              <div className="flex flex-col sm:flex-row items-center gap-4">
                <input
                  type="file"
                  accept=".csv"
                  onChange={(e) => setBatchFile(e.target.files?.[0] || null)}
                  className="text-xs text-[#64748B] file:mr-3 file:py-1.5 file:px-3 file:rounded file:border file:border-[#E5E7EB] file:text-xs file:font-semibold file:bg-[#F8FAFC] file:text-[#111827] hover:file:bg-[#F1F5F9] cursor-pointer"
                />
                <Button
                  variant="primary"
                  size="sm"
                  onClick={handleBatchUpload}
                  disabled={!batchFile || batchLoading}
                  className="flex items-center gap-1.5 shrink-0"
                >
                  <Upload className="w-3.5 h-3.5" />
                  <span>{batchLoading ? "Processing Batch..." : "Inspect CSV Batch"}</span>
                </Button>
              </div>

              {batchResult && (
                <div className="mt-4 pt-4 border-t border-[#E5E7EB] space-y-3">
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
                    <div className="p-2.5 bg-[#F8FAFC] rounded border border-[#E5E7EB]">
                      <span className="text-[10px] text-[#64748B] block font-sans">Total Flows</span>
                      <span className="text-sm font-bold text-[#111827]">{batchResult.total_samples}</span>
                    </div>
                    <div className="p-2.5 bg-[#F8FAFC] rounded border border-[#E5E7EB]">
                      <span className="text-[10px] text-[#64748B] block font-sans">Normal Flows</span>
                      <span className="text-sm font-bold text-[#16A34A]">{batchResult.normal_samples}</span>
                    </div>
                    <div className="p-2.5 bg-[#F8FAFC] rounded border border-[#E5E7EB]">
                      <span className="text-[10px] text-[#64748B] block font-sans">Attacks Detected</span>
                      <span className="text-sm font-bold text-[#DC2626]">{batchResult.attack_samples}</span>
                    </div>
                    <div className="p-2.5 bg-[#F8FAFC] rounded border border-[#E5E7EB]">
                      <span className="text-[10px] text-[#64748B] block font-sans">Avg Latency</span>
                      <span className="text-sm font-bold text-[#2563EB]">{batchResult.average_inference_latency_ms} ms</span>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </Card>
        </div>

        
        <div className="space-y-6">
          
          <Card className="bg-[#FFFFFF]">
            <CardHeader
              title="Detection Result"
              subtitle="Active Model Classification Verdict"
            />
            {currentResult ? (
              <div className="space-y-4 pt-1">
                <div className="flex items-center justify-between">
                  <span className="text-xs text-[#64748B]">Traffic Verdict</span>
                  {currentResult.is_attack ? (
                    <Badge variant="attack" className="flex items-center gap-1 font-bold">
                      <ShieldAlert className="w-3.5 h-3.5" />
                      <span>MALICIOUS ATTACK</span>
                    </Badge>
                  ) : (
                    <Badge variant="normal" className="flex items-center gap-1 font-bold">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      <span>BENIGN / NORMAL</span>
                    </Badge>
                  )}
                </div>

                {currentResult.attack_category && (
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-[#64748B]">Threat Signature</span>
                    <span className="font-semibold text-[#DC2626] font-mono">
                      {currentResult.attack_category}
                    </span>
                  </div>
                )}

                <div className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-[#64748B]">Confidence Score</span>
                    <span className="font-mono font-bold text-[#111827]">
                      {(currentResult.confidence * 100).toFixed(1)}%
                    </span>
                  </div>
                  <div className="w-full h-1.5 bg-[#F1F5F9] rounded-full overflow-hidden">
                    <div
                      className={`h-full ${currentResult.is_attack ? "bg-[#DC2626]" : "bg-[#16A34A]"}`}
                      style={{ width: `${Math.min(100, currentResult.confidence * 100)}%` }}
                    />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2 pt-2 border-t border-[#F1F5F9] text-xs font-mono">
                  <div>
                    <span className="text-[10px] text-[#64748B] block font-sans">INFERENCE LATENCY</span>
                    <span className="font-bold text-[#2563EB]">{currentResult.inference_latency_ms.toFixed(2)} ms</span>
                  </div>
                  <div>
                    <span className="text-[10px] text-[#64748B] block font-sans">ACTIVE DETECTOR</span>
                    <span className="font-semibold text-[#111827] truncate block" title={currentResult.model_name}>
                      {currentResult.model_name}
                    </span>
                  </div>
                </div>

                {currentResult.alert_id && (
                  <div className="p-2.5 bg-[#FEF2F2] border border-[#FECACA] rounded text-xs text-[#DC2626] flex items-center gap-2">
                    <AlertTriangle className="w-4 h-4 shrink-0" />
                    <span>Security Alert logged to SOC Queue</span>
                  </div>
                )}
              </div>
            ) : (
              <div className="py-8 text-center text-xs text-[#94A3B8]">
                Submit a flow or pick an attack preset above to trigger active-model inspection.
              </div>
            )}
          </Card>

          
          <Card className="bg-[#FFFFFF]">
            <CardHeader
              title="Demonstration Traffic Generator"
              subtitle="Simulated Synthetic Flow Streamer (Non-Blocking)"
            />
            <div className="space-y-4">
              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-[#64748B]">Generation Rate</span>
                  <span className="font-mono font-bold text-[#111827]">{simRate} flows/sec</span>
                </div>
                <input
                  type="range"
                  min="1"
                  max="20"
                  value={simRate}
                  disabled={isSimRunning}
                  onChange={(e) => setSimRate(Number(e.target.value))}
                  className="w-full accent-[#2563EB] cursor-pointer"
                />
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs">
                <div>
                  <label className="text-[11px] text-[#64748B] block font-medium">Attack Ratio</label>
                  <select
                    value={simAttackRatio}
                    disabled={isSimRunning}
                    onChange={(e) => setSimAttackRatio(Number(e.target.value))}
                    className="w-full mt-1 text-xs border border-[#E5E7EB] rounded bg-[#FFFFFF] px-2 py-1.5 text-[#111827]"
                  >
                    <option value="0.10">10% Attacks</option>
                    <option value="0.25">25% Attacks</option>
                    <option value="0.50">50% Attacks</option>
                    <option value="0.80">80% Heavy Attacks</option>
                  </select>
                </div>
                <div>
                  <label className="text-[11px] text-[#64748B] block font-medium">Simulation Mode</label>
                  <select
                    value={simMode}
                    disabled={isSimRunning}
                    onChange={(e) => setSimMode(e.target.value)}
                    className="w-full mt-1 text-xs border border-[#E5E7EB] rounded bg-[#FFFFFF] px-2 py-1.5 text-[#111827]"
                  >
                    <option value="mixed">Mixed Traffic</option>
                    <option value="benign_only">Benign Only</option>
                    <option value="attack_heavy">Attack Focused</option>
                  </select>
                </div>
              </div>

              <Button
                variant={isSimRunning ? "outline" : "primary"}
                onClick={handleToggleSimulator}
                disabled={simLoading}
                className={`w-full flex items-center justify-center gap-2 h-9 ${
                  isSimRunning ? "border-[#DC2626] text-[#DC2626] hover:bg-[#FEF2F2]" : ""
                }`}
              >
                {isSimRunning ? (
                  <>
                    <Square className="w-3.5 h-3.5" />
                    <span>Stop Demonstration Generator</span>
                  </>
                ) : (
                  <>
                    <Play className="w-3.5 h-3.5" />
                    <span>Start Demonstration Generator</span>
                  </>
                )}
              </Button>

              {isSimRunning && (
                <div className="p-2.5 bg-[#EFF6FF] border border-[#BFDBFE] rounded text-xs text-[#2563EB] flex items-center gap-2 font-mono">
                  <span className="w-2 h-2 rounded-full bg-[#2563EB] animate-ping" />
                  <span>Simulating demonstration traffic ({streamStatus?.simulator.total_generated ?? 0} flows sent)</span>
                </div>
              )}
            </div>
          </Card>
        </div>
      </div>

      
      <Card className="bg-[#FFFFFF]">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 gap-2 border-b border-[#F1F5F9]">
          <div>
            <h3 className="text-sm font-bold text-[#111827]">Live Event Queue & Detection Feed</h3>
            <p className="text-xs text-[#64748B]">
              Real-time classification stream processed by the active production detector.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <label className="flex items-center gap-1.5 text-xs text-[#64748B] cursor-pointer">
              <input
                type="checkbox"
                checked={autoRefreshFeed}
                onChange={(e) => setAutoRefreshFeed(e.target.checked)}
                className="accent-[#2563EB]"
              />
              <span>Live Auto-Refresh</span>
            </label>
          </div>
        </div>

        <div className="overflow-x-auto pt-2">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Timestamp</TableHead>
                <TableHead>Source IP</TableHead>
                <TableHead>Destination IP</TableHead>
                <TableHead>Port</TableHead>
                <TableHead>Proto</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Threat Category</TableHead>
                <TableHead>Confidence</TableHead>
                <TableHead>Latency</TableHead>
              </TableRow>
            </TableHeader>
            <tbody>
              {liveEvents.length > 0 ? (
                liveEvents.slice(0, 15).map((ev) => (
                  <TableRow key={ev.id} className={ev.is_attack ? "bg-[#FEF2F2]/30" : ""}>
                    <TableCell className="font-mono text-xs text-[#64748B] whitespace-nowrap">
                      {new Date(ev.timestamp).toLocaleTimeString()}
                    </TableCell>
                    <TableCell className="font-mono text-xs text-[#111827]">
                      {ev.source_ip}
                    </TableCell>
                    <TableCell className="font-mono text-xs text-[#111827]">
                      {ev.destination_ip}
                    </TableCell>
                    <TableCell className="font-mono text-xs text-[#64748B]">
                      {ev.destination_port || ev.port || 80}
                    </TableCell>
                    <TableCell className="font-mono text-xs text-[#64748B]">
                      {ev.protocol}
                    </TableCell>
                    <TableCell>
                      {ev.is_attack ? (
                        <Badge variant="attack">ATTACK</Badge>
                      ) : (
                        <Badge variant="normal">NORMAL</Badge>
                      )}
                    </TableCell>
                    <TableCell className="text-xs text-[#111827] font-semibold">
                      {ev.attack_category || (ev.is_attack ? "Anomaly" : "—")}
                    </TableCell>
                    <TableCell className="font-mono text-xs font-semibold text-[#111827]">
                      {(ev.confidence * 100).toFixed(1)}%
                    </TableCell>
                    <TableCell className="font-mono text-xs text-[#2563EB]">
                      {ev.inference_latency_ms ? ev.inference_latency_ms.toFixed(2) : "1.20"} ms
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                <TableRow>
                  <TableCell colSpan={9} className="text-center py-6 text-xs text-[#94A3B8]">
                    No detection events recorded in this session. Start the demonstration generator or run a test flow above.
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
