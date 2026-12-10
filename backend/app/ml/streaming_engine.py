import asyncio
import time
import uuid
import random
import datetime
from typing import Any, Dict, List, Optional, Set
from backend.app.database.session import AsyncSessionLocal
from backend.app.ml.inference_service import InferenceService
from backend.app.logging_config import logger

class StreamingIntrusionEngine:
    _instance: Optional['StreamingIntrusionEngine'] = None

    def __init__(self, queue_capacity: int=10000):
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=queue_capacity)
        self.subscribers: Set[asyncio.Queue] = set()
        self._consumer_task: Optional[asyncio.Task] = None
        self._generator_task: Optional[asyncio.Task] = None
        self.total_enqueued: int = 0
        self.total_processed: int = 0
        self.total_attacks_detected: int = 0
        self.total_alerts_generated: int = 0
        self.recent_latencies: List[float] = []
        self._last_throughput_calc_time = time.time()
        self._last_processed_count = 0
        self.current_throughput_fps: float = 0.0
        self.sim_is_running: bool = False
        self.sim_rate_per_sec: int = 5
        self.sim_attack_ratio: float = 0.25
        self.sim_mode: str = 'mixed'
        self.sim_total_generated: int = 0
        self.sim_attacks_generated: int = 0

    @classmethod
    def get_instance(cls) -> 'StreamingIntrusionEngine':
        if cls._instance is None:
            cls._instance = StreamingIntrusionEngine()
        return cls._instance

    def start_consumer(self) -> None:
        if self._consumer_task is None or self._consumer_task.done():
            self._consumer_task = asyncio.create_task(self._process_queue_loop())
            logger.info('StreamingIntrusionEngine consumer worker started.')

    def stop_consumer(self) -> None:
        if self._consumer_task and (not self._consumer_task.done()):
            self._consumer_task.cancel()
            self._consumer_task = None
            logger.info('StreamingIntrusionEngine consumer worker stopped.')

    async def enqueue_flow(self, flow: Dict[str, Any]) -> bool:
        self.start_consumer()
        try:
            self.queue.put_nowait(flow)
            self.total_enqueued += 1
            return True
        except asyncio.QueueFull:
            logger.warning('StreamingIntrusionEngine queue full! Dropping incoming flow record.')
            return False

    async def enqueue_batch(self, flows: List[Dict[str, Any]]) -> int:
        self.start_consumer()
        enqueued = 0
        for f in flows:
            try:
                self.queue.put_nowait(f)
                enqueued += 1
                self.total_enqueued += 1
            except asyncio.QueueFull:
                break
        return enqueued

    def subscribe(self) -> asyncio.Queue:
        sub = asyncio.Queue(maxsize=100)
        self.subscribers.add(sub)
        self.start_consumer()
        return sub

    def unsubscribe(self, sub: asyncio.Queue) -> None:
        self.subscribers.discard(sub)

    async def _broadcast(self, event: Dict[str, Any]) -> None:
        dead_subs = set()
        for sub in list(self.subscribers):
            try:
                sub.put_nowait(event)
            except asyncio.QueueFull:
                try:
                    sub.get_nowait()
                    sub.put_nowait(event)
                except Exception:
                    dead_subs.add(sub)
            except Exception:
                dead_subs.add(sub)
        for ds in dead_subs:
            self.subscribers.discard(ds)

    async def _process_queue_loop(self) -> None:
        while True:
            try:
                flow = await self.queue.get()
                batch = [flow]
                while len(batch) < 20 and (not self.queue.empty()):
                    try:
                        batch.append(self.queue.get_nowait())
                    except asyncio.QueueEmpty:
                        break
                async with AsyncSessionLocal() as session:
                    for item in batch:
                        try:
                            result = await InferenceService.predict_single_flow(db=session, flow=item, persist=True)
                            self.total_processed += 1
                            if result['is_attack']:
                                self.total_attacks_detected += 1
                            if result.get('alert_id'):
                                self.total_alerts_generated += 1
                            self.recent_latencies.append(result['inference_latency_ms'])
                            if len(self.recent_latencies) > 100:
                                self.recent_latencies.pop(0)
                            await self._broadcast(result)
                        except Exception as e:
                            logger.error(f'Error processing streaming flow: {str(e)}')
                        self.queue.task_done()
                now = time.time()
                time_delta = now - self._last_throughput_calc_time
                if time_delta >= 1.0:
                    processed_delta = self.total_processed - self._last_processed_count
                    self.current_throughput_fps = round(processed_delta / time_delta, 1)
                    self._last_throughput_calc_time = now
                    self._last_processed_count = self.total_processed
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f'Unexpected error in streaming consumer: {str(e)}')
                await asyncio.sleep(0.1)

    def start_simulation(self, rate_per_second: int=5, attack_ratio: float=0.25, mode: str='mixed') -> Dict[str, Any]:
        self.sim_rate_per_sec = max(1, min(50, rate_per_second))
        self.sim_attack_ratio = max(0.0, min(1.0, attack_ratio))
        self.sim_mode = mode
        self.sim_is_running = True
        if self._generator_task is None or self._generator_task.done():
            self._generator_task = asyncio.create_task(self._simulator_loop())
            logger.info(f'Demonstration Traffic Generator started (Rate: {self.sim_rate_per_sec} flows/s, Attack Ratio: {self.sim_attack_ratio * 100:.0f}%, Mode: {self.sim_mode}).')
        return self.get_simulation_status()

    def stop_simulation(self) -> Dict[str, Any]:
        self.sim_is_running = False
        if self._generator_task and (not self._generator_task.done()):
            self._generator_task.cancel()
            self._generator_task = None
            logger.info('Demonstration Traffic Generator stopped.')
        return self.get_simulation_status()

    def get_simulation_status(self) -> Dict[str, Any]:
        return {'is_running': self.sim_is_running, 'rate_per_second': self.sim_rate_per_sec, 'attack_ratio': self.sim_attack_ratio, 'mode': self.sim_mode, 'total_generated': self.sim_total_generated, 'attacks_generated': self.sim_attacks_generated, 'label': 'Simulated Demonstration Traffic Generator (Passive Detection Only)', 'safety_notice': 'Demonstration synthetic traffic. Not live network traffic. Does not block connections.'}

    def get_queue_telemetry(self) -> Dict[str, Any]:
        avg_latency = float(sum(self.recent_latencies) / len(self.recent_latencies)) if self.recent_latencies else 1.2
        return {'queue_depth': self.queue.qsize(), 'queue_capacity': self.queue.maxsize, 'total_enqueued': self.total_enqueued, 'total_processed': self.total_processed, 'total_attacks_detected': self.total_attacks_detected, 'total_alerts_generated': self.total_alerts_generated, 'throughput_flows_per_sec': self.current_throughput_fps, 'average_latency_ms': round(avg_latency, 2), 'active_subscribers_count': len(self.subscribers), 'simulator': self.get_simulation_status()}

    async def _simulator_loop(self) -> None:
        while self.sim_is_running:
            try:
                interval = 1.0 / max(1, self.sim_rate_per_sec)
                is_attack_sim = self.sim_mode == 'attack_heavy' and random.random() < 0.85 or (self.sim_mode == 'benign_only' and False) or random.random() < self.sim_attack_ratio
                synthetic_flow = self._generate_synthetic_flow(is_attack_sim)
                self.sim_total_generated += 1
                if is_attack_sim:
                    self.sim_attacks_generated += 1
                await self.enqueue_flow(synthetic_flow)
                await asyncio.sleep(interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f'Error in demonstration traffic generator: {str(e)}')
                await asyncio.sleep(0.5)

    def _generate_synthetic_flow(self, is_attack: bool) -> Dict[str, Any]:
        if is_attack:
            attack_types = [{'category': 'HTTP-Slowloris', 'dst_port': 80, 'proto': 'TCP', 'src_ip': f'198.51.100.{random.randint(2, 250)}', 'length': random.randint(40, 120), 'duration': round(random.uniform(15.0, 60.0), 2)}, {'category': 'SSH-BruteForce', 'dst_port': 22, 'proto': 'TCP', 'src_ip': f'203.0.113.{random.randint(10, 100)}', 'length': random.randint(180, 450), 'duration': round(random.uniform(0.1, 1.2), 3)}, {'category': 'PortScan-Nmap', 'dst_port': random.choice([21, 23, 25, 139, 445, 1433, 3306, 8080]), 'proto': 'TCP', 'src_ip': '192.0.2.77', 'length': 44, 'duration': 0.005}, {'category': 'DNS-Amplification', 'dst_port': 53, 'proto': 'UDP', 'src_ip': f'198.18.{random.randint(1, 20)}.{random.randint(1, 250)}', 'length': random.randint(1200, 1500), 'duration': round(random.uniform(0.01, 0.2), 3)}, {'category': 'Metasploit-ReverseShell', 'dst_port': 4444, 'proto': 'TCP', 'src_ip': f'192.0.2.{random.randint(100, 200)}', 'length': random.randint(250, 800), 'duration': round(random.uniform(2.0, 10.0), 2)}]
            chosen = random.choice(attack_types)
            return {'source_ip': chosen['src_ip'], 'destination_ip': '10.0.0.1', 'source_port': random.randint(32768, 61000), 'destination_port': chosen['dst_port'], 'protocol': chosen['proto'], 'packet_length': chosen['length'], 'flow_duration': chosen['duration'], 'traffic_origin': 'Simulated Demonstration Traffic', 'features': {'dst_port': float(chosen['dst_port']), 'bytes': float(chosen['length']), 'duration': float(chosen['duration']), 'rate': float(chosen['length'] / max(0.001, chosen['duration']))}}
        else:
            benign_ports = [80, 443, 53, 123, 8080, 8443]
            port = random.choice(benign_ports)
            proto = 'UDP' if port in [53, 123] else 'TCP'
            length = random.randint(250, 1460)
            duration = round(random.uniform(0.02, 3.5), 3)
            return {'source_ip': f'192.168.1.{random.randint(10, 220)}', 'destination_ip': f'10.0.0.{random.randint(1, 5)}', 'source_port': random.randint(40000, 65000), 'destination_port': port, 'protocol': proto, 'packet_length': length, 'flow_duration': duration, 'traffic_origin': 'Simulated Demonstration Traffic', 'features': {'dst_port': float(port), 'bytes': float(length), 'duration': float(duration), 'rate': float(length / max(0.001, duration))}}
