"use client";

import React, { useState } from "react";
import { cn } from "@/lib/utils";

export interface BarDatum {
  label: string;
  value: number;
  color?: string;
}

interface BarChartProps {
  data: BarDatum[];
  height?: number;
  valueSuffix?: string;
  className?: string;
}

export function BarChart({
  data,
  height = 180,
  valueSuffix = "",
  className,
}: BarChartProps) {
  const [hovered, setHovered] = useState<BarDatum | null>(null);
  const maxValue = Math.max(...data.map((d) => d.value), 1);

  return (
    <div className={cn("w-full flex flex-col justify-end bg-white relative", className)}>
      
      <div className="h-5 mb-2 text-right">
        {hovered ? (
          <span className="text-[11px] text-[#111827] font-medium bg-[#F8FAFC] border border-[#E5E7EB] px-2 py-0.5 rounded">
            {hovered.label}: <span className="font-mono font-semibold">{hovered.value.toLocaleString()}{valueSuffix}</span>
          </span>
        ) : (
          <span className="text-[11px] text-[#94A3B8]">Hover over bars to inspect</span>
        )}
      </div>

      
      <div
        style={{ height }}
        className="w-full flex items-end justify-between gap-3 border-b border-l border-[#E5E7EB] px-2 pt-4 pb-1"
      >
        {data.map((item, idx) => {
          const heightPct = Math.max((item.value / maxValue) * 100, 2);
          const barColor = item.color || "#2563EB";

          return (
            <div
              key={idx}
              className="flex-1 flex flex-col items-center h-full justify-end group cursor-pointer"
              onMouseEnter={() => setHovered(item)}
              onMouseLeave={() => setHovered(null)}
            >
              <div
                style={{
                  height: `${heightPct}%`,
                  backgroundColor: barColor,
                }}
                className="w-full max-w-[40px] rounded-t-sm transition-all duration-200 group-hover:opacity-85"
              />
              <span className="text-[10px] text-[#64748B] mt-2 truncate w-full text-center">
                {item.label}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export interface LinePoint {
  x: string;
  y: number;
}

interface LineChartProps {
  data: LinePoint[];
  height?: number;
  strokeColor?: string;
  label?: string;
  className?: string;
}

export function LineChart({
  data,
  height = 180,
  strokeColor = "#2563EB",
  label,
  className,
}: LineChartProps) {
  const [activePoint, setActivePoint] = useState<LinePoint | null>(null);

  if (!data || data.length < 2) return null;

  const width = 500;
  const padding = 20;
  const innerWidth = width - padding * 2;
  const innerHeight = height - padding * 2;

  const minY = Math.min(...data.map((d) => d.y));
  const maxY = Math.max(...data.map((d) => d.y), minY + 1);

  const getX = (idx: number) => padding + (idx / (data.length - 1)) * innerWidth;
  const getY = (val: number) => height - padding - ((val - minY) / (maxY - minY)) * innerHeight;

  const pointsString = data.map((d, i) => `${getX(i)},${getY(d.y)}`).join(" ");

  return (
    <div className={cn("w-full bg-white relative", className)}>
      
      <div className="flex justify-between items-center mb-2 text-[11px]">
        <span className="text-[#64748B]">{label || "Telemetry Trend"}</span>
        {activePoint ? (
          <span className="font-mono text-[#111827] font-medium bg-[#F8FAFC] border border-[#E5E7EB] px-2 py-0.5 rounded">
            {activePoint.x}: {activePoint.y}
          </span>
        ) : (
          <span className="text-[#94A3B8]">Range: {minY} - {maxY}</span>
        )}
      </div>

      <svg viewBox={`0 0 ${width} ${height}`} className="w-full overflow-visible border-b border-l border-[#E5E7EB]">
        
        <line x1={padding} y1={padding} x2={width - padding} y2={padding} stroke="#F1F5F9" strokeWidth="1" />
        <line x1={padding} y1={height / 2} x2={width - padding} y2={height / 2} stroke="#F1F5F9" strokeWidth="1" />
        <line x1={padding} y1={height - padding} x2={width - padding} y2={height - padding} stroke="#F1F5F9" strokeWidth="1" />

        
        <polyline
          fill="none"
          stroke={strokeColor}
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          points={pointsString}
        />

        
        {data.map((d, i) => (
          <circle
            key={i}
            cx={getX(i)}
            cy={getY(d.y)}
            r={activePoint === d ? 4 : 2.5}
            fill="#FFFFFF"
            stroke={strokeColor}
            strokeWidth="2"
            className="cursor-pointer transition-all hover:r-5"
            onMouseEnter={() => setActivePoint(d)}
            onMouseLeave={() => setActivePoint(null)}
          />
        ))}
      </svg>

      
      <div className="flex justify-between text-[10px] text-[#94A3B8] px-2 mt-1">
        <span>{data[0]?.x}</span>
        <span>{data[Math.floor(data.length / 2)]?.x}</span>
        <span>{data[data.length - 1]?.x}</span>
      </div>
    </div>
  );
}

export interface DonutDatum {
  label: string;
  value: number;
  color: string;
}

interface DonutChartProps {
  data: DonutDatum[];
  size?: number;
  innerRadius?: number;
  title?: string;
}

export function DonutChart({
  data,
  size = 140,
  innerRadius = 45,
  title,
}: DonutChartProps) {
  const total = data.reduce((acc, curr) => acc + curr.value, 0) || 1;
  const radius = size / 2;
  let cumulativeAngle = 0;

  const slices = data.map((d) => {
    const fraction = d.value / total;
    const angle = fraction * 360;
    const startAngle = cumulativeAngle;
    cumulativeAngle += angle;

    const startRad = ((startAngle - 90) * Math.PI) / 180;
    const endRad = (((startAngle + angle) - 90) * Math.PI) / 180;

    const x1 = radius + radius * Math.cos(startRad);
    const y1 = radius + radius * Math.sin(startRad);
    const x2 = radius + radius * Math.cos(endRad);
    const y2 = radius + radius * Math.sin(endRad);

    const ix1 = radius + innerRadius * Math.cos(endRad);
    const iy1 = radius + innerRadius * Math.sin(endRad);
    const ix2 = radius + innerRadius * Math.cos(startRad);
    const iy2 = radius + innerRadius * Math.sin(startRad);

    const largeArc = angle > 180 ? 1 : 0;

    const pathData = `
      M ${x1} ${y1}
      A ${radius} ${radius} 0 ${largeArc} 1 ${x2} ${y2}
      L ${ix1} ${iy1}
      A ${innerRadius} ${innerRadius} 0 ${largeArc} 0 ${ix2} ${iy2}
      Z
    `;

    return {
      ...d,
      path: pathData,
      fraction,
    };
  });

  return (
    <div className="flex items-center gap-5">
      <div className="relative shrink-0" style={{ width: size, height: size }}>
        <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
          {slices.map((slice, i) => (
            <path
              key={i}
              d={slice.path}
              fill={slice.color}
              className="hover:opacity-85 transition-opacity"
            />
          ))}
        </svg>
        {title && (
          <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
            <span className="text-[10px] text-[#64748B] font-medium leading-tight">Total</span>
            <span className="text-xs font-bold text-[#111827]">{total.toLocaleString()}</span>
          </div>
        )}
      </div>

      
      <div className="space-y-1.5 flex-1">
        {data.map((item, i) => (
          <div key={i} className="flex items-center justify-between text-xs">
            <div className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-xs shrink-0" style={{ backgroundColor: item.color }} />
              <span className="text-[#64748B] truncate">{item.label}</span>
            </div>
            <span className="font-mono font-medium text-[#111827]">
              {((item.value / total) * 100).toFixed(1)}%
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
