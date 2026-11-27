"use client";

import React, { useEffect, useRef, useState } from "react";
import * as echarts from "echarts";
import { Download, Maximize2, Minimize2 } from "lucide-react";
import { useTheme } from "@/components/providers";
import { Card, EmptyState, ErrorBanner, Skeleton } from "@/components/ui";

interface EChartsBoxProps {
  title: string;
  subtitle?: string;
  ariaLabel: string;
  option: Record<string, any> | null;
  loading?: boolean;
  error?: string | null;
  emptyTitle?: string;
  emptyDescription?: string;
  heightClass?: string;
}

export function EChartsBox({
  title,
  subtitle,
  ariaLabel,
  option,
  loading = false,
  error = null,
  emptyTitle = "No chart data",
  emptyDescription = "Data will appear here once records are available.",
  heightClass = "h-72",
}: EChartsBoxProps) {
  const { theme } = useTheme();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<echarts.ECharts | null>(null);
  const [fullscreen, setFullscreen] = useState(false);

  useEffect(() => {
    if (!containerRef.current || !option) return;
    const instance = echarts.init(containerRef.current, theme === "dark" ? "dark" : undefined, {
      renderer: "canvas",
    });
    chartRef.current = instance;
    instance.setOption({
      backgroundColor: "transparent",
      ...option,
    });

    const observer = new ResizeObserver(() => {
      instance.resize();
    });
    observer.observe(containerRef.current);

    return () => {
      observer.disconnect();
      instance.dispose();
      chartRef.current = null;
    };
  }, [option, theme, fullscreen]);

  const exportImage = (type: "png" | "svg") => {
    if (!chartRef.current) return;
    const url = chartRef.current.getDataURL({
      type: type === "png" ? "png" : "svg",
      pixelRatio: 2,
      backgroundColor: theme === "dark" ? "#0f172a" : "#ffffff",
    });
    const a = document.createElement("a");
    a.href = url;
    a.download = `${title.toLowerCase().replace(/[^a-z0-9]+/g, "_")}.${type}`;
    a.click();
  };

  return (
    <Card
      className={
        fullscreen
          ? "fixed inset-4 z-50 flex flex-col p-6 shadow-2xl overflow-auto"
          : "p-5 space-y-3"
      }
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold">{title}</h2>
          {subtitle && <p className="text-xs text-muted-foreground">{subtitle}</p>}
        </div>
        {option && !loading && !error && (
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => exportImage("png")}
              title="Export PNG"
              aria-label={`Export ${title} as PNG`}
              className="rounded border border-border px-2 py-1 text-[11px] text-muted-foreground hover:bg-muted hover:text-foreground"
            >
              <Download className="inline h-3 w-3 mr-1" />
              PNG
            </button>
            <button
              type="button"
              onClick={() => setFullscreen((v) => !v)}
              title={fullscreen ? "Exit Fullscreen" : "Fullscreen"}
              aria-label={fullscreen ? "Exit Fullscreen" : `Fullscreen ${title}`}
              className="rounded border border-border p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
            >
              {fullscreen ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
            </button>
          </div>
        )}
      </div>

      {loading ? (
        <Skeleton className={heightClass} />
      ) : error ? (
        <ErrorBanner message={error} />
      ) : !option ? (
        <EmptyState title={emptyTitle} description={emptyDescription} />
      ) : (
        <div
          ref={containerRef}
          role="img"
          aria-label={ariaLabel}
          className={fullscreen ? "flex-1 min-h-[420px] w-full" : `${heightClass} w-full`}
        />
      )}
    </Card>
  );
}
