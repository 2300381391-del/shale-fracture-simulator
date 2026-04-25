import { useEffect, useMemo, useRef, useState } from 'react';
import {
  cloneDefaults,
  commandForPython,
  engineeringReportCommand,
  buildEngineeringReport,
  experimentModes,
  fractureProfile,
  paperFitPoints,
  parseEngineeringFile,
  previewVelocity,
  setDeepValue,
  simulatePreview,
} from './simulator.js';
import literature from '../data/literature-calibration.json';

const controls = [
  ['geometry.fractureLengthUm', '裂缝长度', 'um', 300, 1200, 10],
  ['geometry.meanApertureUm', '平均开度', 'um', 30, 140, 1],
  ['geometry.roughnessAmplitudeUm', '粗糙幅度', 'um', 0, 28, 1],
  ['geometry.jrc', 'JRC 粗糙度', '', 8, 16, 0.1],
  ['wettability.meanContactAngleDeg', '接触角均值', 'deg', 20, 90, 1],
  ['wettability.contactAngleStdDeg', '接触角离散', 'deg', 0, 28, 1],
  ['wettability.calibratedContactAngleBiasDeg', '接触角校正', 'deg', -25, 25, 0.1],
  ['wettability.mineralPatchFraction', '矿物润湿斑块', '', 0, 0.65, 0.01],
  ['flowControl.flowRateUlMin', '注入流量', 'uL/min', 0, 8, 0.1],
  ['flowControl.backPressurePsi', '背压', 'psi', 0, 10, 0.1],
  ['fluids.waterViscosityCp', '水相黏度', 'cP', 0.4, 3, 0.05],
  ['fluids.oilViscosityCp', '油相黏度', 'cP', 0.5, 5, 0.05],
  ['fluids.interfacialTensionMnM', '有效界面张力', 'mN/m', 0.00002, 0.0025, 0.00001],
  ['deformation.complianceUmPerPsi', '裂缝顺应性', 'um/psi', 0, 6, 0.1],
];

function getPath(source, path) {
  return path.split('.').reduce((cursor, key) => cursor[key], source);
}

function formatControlValue(value, step) {
  if (step < 0.001) return value.toFixed(5);
  if (step < 1) return value.toFixed(2);
  return value.toFixed(0);
}

export default function App() {
  const [params, setParams] = useState(() => cloneDefaults());
  const [running, setRunning] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [history, setHistory] = useState([]);
  const [importNote, setImportNote] = useState('');
  const [engineeringRows, setEngineeringRows] = useState([]);
  const [engineeringNote, setEngineeringNote] = useState('');
  const canvasRef = useRef(null);
  const preview = useMemo(() => simulatePreview(params, elapsed, history), [elapsed, history, params]);
  const profile = useMemo(() => fractureProfile(params, 180), [params]);
  const fitPoints = useMemo(() => paperFitPoints(params), [params]);
  const engineeringReport = useMemo(() => buildEngineeringReport(engineeringRows, params), [engineeringRows, params]);

  useEffect(() => {
    if (!running) return undefined;
    const timer = window.setInterval(() => {
      setElapsed((value) => value + 1 / params.flowControl.frameRateFps);
      setHistory((value) => simulatePreview(params, elapsed + 1 / params.flowControl.frameRateFps, value).history);
    }, 1000 / params.flowControl.frameRateFps);
    return () => window.clearInterval(timer);
  }, [elapsed, params, running]);

  useEffect(() => {
    drawMicroscope(canvasRef.current, params, profile, preview);
  }, [params, preview, profile]);

  const update = (path, rawValue) => {
    const value = Number(rawValue);
    setParams((current) => setDeepValue(current, path, value));
  };

  const selectMode = (mode) => {
    setParams((current) => setDeepValue(current, 'flowControl.mode', mode));
    setElapsed(0);
    setHistory([]);
  };

  const exportJson = () => {
    const blob = new Blob([JSON.stringify(params, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'shale-fracture-params.json';
    link.click();
    URL.revokeObjectURL(url);
  };

  const importJson = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      const next = JSON.parse(text);
      setParams(next);
      setElapsed(0);
      setHistory([]);
      setImportNote(`已导入 ${file.name}`);
    } catch (error) {
      setImportNote(`导入失败: ${error.message}`);
    }
  };

  const importEngineeringData = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    try {
      const rows = await parseEngineeringFile(file);
      setEngineeringRows(rows);
      setEngineeringNote(`Loaded ${rows.length} engineering rows from ${file.name}`);
    } catch (error) {
      setEngineeringNote(`Engineering data import failed: ${error.message}`);
    }
  };

  return (
    <main className="app-shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">Utica shale micromodel</p>
          <h1>Shale Fracture Simulator</h1>
        </div>
        <div className="topbar-metrics">
          <Metric label="速度" value={preview.velocity.toFixed(2)} unit="um/s" />
          <Metric label="前缘" value={preview.frontUm.toFixed(0)} unit="um" />
          <Metric label="开度" value={meanAperture(profile).toFixed(1)} unit="um" />
        </div>
      </header>

      <section className="workspace">
        <aside className="parameter-rail">
          <div className="rail-heading">
            <span className="icon-sliders" aria-hidden="true" />
            <div>
              <h2>参数控制</h2>
              <p>论文默认值 + assumed calibration</p>
            </div>
          </div>
          <div className="mode-grid" aria-label="实验模式">
            {experimentModes.map((mode) => (
              <button
                className={params.flowControl.mode === mode.id ? 'mode active' : 'mode'}
                key={mode.id}
                onClick={() => selectMode(mode.id)}
                type="button"
              >
                <span>{mode.label}</span>
                <small>{mode.short}</small>
              </button>
            ))}
          </div>
          <div className="control-list">
            {controls.map(([path, label, unit, min, max, step]) => (
              <label className="range-control" key={path}>
                <span>
                  {label}
                  <b>
                    {formatControlValue(Number(getPath(params, path)), step)} {unit}
                  </b>
                </span>
                <input
                  type="range"
                  min={min}
                  max={max}
                  step={step}
                  value={getPath(params, path)}
                  onChange={(event) => update(path, event.target.value)}
                />
              </label>
            ))}
          </div>
        </aside>

        <section className="microscope-panel">
          <div className="panel-title-row">
            <div>
              <p className="eyebrow">60x microscope viewport</p>
              <h2>{experimentModes.find((mode) => mode.id === params.flowControl.mode)?.short}</h2>
            </div>
            <div className="legend">
              <span><i className="water" />water</span>
              <span><i className="oil" />oil</span>
              <span><i className="heat" />aperture</span>
            </div>
          </div>
          <div className="canvas-shell">
            <canvas ref={canvasRef} width="980" height="520" aria-label="两相流动显微模拟画布" />
          </div>
          <div className="transport-strip">
            <IconButton label={running ? 'Pause' : 'Run'} onClick={() => setRunning((value) => !value)}>
              {running ? <PauseIcon /> : <PlayIcon />}
            </IconButton>
            <IconButton
              label="Reset"
              onClick={() => {
                setRunning(false);
                setElapsed(0);
                setHistory([]);
              }}
            >
              <ResetIcon />
            </IconButton>
            <button className="text-action" onClick={exportJson} type="button">导出 JSON</button>
            <label className="file-action">
              导入 JSON
              <input accept="application/json" type="file" onChange={importJson} />
            </label>
            <div className="timeline">
              <span style={{ width: `${Math.min(100, preview.saturation * 100)}%` }} />
            </div>
            <strong>{elapsed.toFixed(1)} s</strong>
          </div>
        </section>

        <aside className="analysis-rail">
          <SystemSchematic params={params} />
          <LiteraturePanel literature={literature} />
          <EngineeringDataPanel report={engineeringReport} note={engineeringNote} onImport={importEngineeringData} />
          <ChartPanel title="速度 - 接触角校准" subtitle="Table 1 vs simplified preview">
            <CalibrationChart points={fitPoints} />
          </ChartPanel>
          <ChartPanel title="运行历史" subtitle="front velocity and aperture">
            <HistoryChart history={preview.history} />
          </ChartPanel>
          <div className="command-box">
            <p className="eyebrow">Python batch core</p>
            <code>{commandForPython()}</code>
            {importNote ? <span>{importNote}</span> : null}
          </div>
        </aside>
      </section>
    </main>
  );
}

function LiteraturePanel({ literature }) {
  const sources = literature.sources || [];
  const primary = sources.filter((source) => String(source.role).includes('calibration')).length;
  const upgrade = sources.filter((source) => String(source.role).includes('upgrade')).length;
  return (
    <section className="literature-panel">
      <div>
        <h3>文献学习库</h3>
        <p>{sources.length} sources, {primary} calibration, {upgrade} upgrade candidates</p>
      </div>
      <div className="evidence-list">
        {sources.slice(0, 4).map((source) => (
          <a key={source.id} href={source.url} target="_blank" rel="noreferrer">
            <span>{source.year}</span>
            {source.title}
          </a>
        ))}
      </div>
    </section>
  );
}

function EngineeringDataPanel({ report, note, onImport }) {
  return (
    <section className="engineering-panel">
      <div className="panel-headline">
        <div>
          <h3>工程数据报告</h3>
          <p>Upload CSV/JSON with contactAngleDeg and velocityUmS</p>
        </div>
        <label className="mini-file-action">
          Upload
          <input accept=".csv,application/json" type="file" onChange={onImport} />
        </label>
      </div>
      <div className="report-kpis">
        <Metric label="rows" value={report.rowCount || 0} unit="" />
        <Metric label="RMSE" value={Number.isFinite(report.rmse) ? report.rmse.toFixed(2) : '--'} unit="um/s" />
      </div>
      {report.usableCount ? (
        <>
          <EngineeringScatter rows={report.rows} />
          <ResidualBars rows={report.rows} />
          <ul className="report-notes">
            {report.recommendations.map((item) => <li key={item}>{item}</li>)}
          </ul>
        </>
      ) : (
        <div className="empty-chart">上传工程 CSV/JSON 后自动生成解释报告</div>
      )}
      <code className="inline-command">{engineeringReportCommand()}</code>
      {note ? <p className="upload-note">{note}</p> : null}
    </section>
  );
}

function EngineeringScatter({ rows }) {
  const width = 320;
  const height = 150;
  const values = rows.flatMap((row) => [row.velocityUmS, row.predictedUmS]).filter(Number.isFinite);
  const max = Math.max(...values, 1);
  const map = (value) => 28 + (value / max) * (width - 52);
  const mapY = (value) => height - 24 - (value / max) * (height - 44);
  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="chart-svg compact" role="img" aria-label="工程数据观测预测散点图">
      <line x1="28" y1="12" x2="28" y2={height - 24} />
      <line x1="28" y1={height - 24} x2={width - 16} y2={height - 24} />
      <line x1="28" y1={height - 24} x2={width - 18} y2="14" className="fit-line muted-line" />
      {rows.map((row) => (
        <circle key={`${row.index}-${row.velocityUmS}`} cx={map(row.velocityUmS)} cy={mapY(row.predictedUmS)} r="4" />
      ))}
      <text x="32" y="20">predicted</text>
      <text x={width - 80} y={height - 6}>observed</text>
    </svg>
  );
}

function ResidualBars({ rows }) {
  const width = 320;
  const height = 126;
  const maxAbs = Math.max(...rows.map((row) => Math.abs(row.residualUmS)), 1);
  const base = height / 2;
  const step = (width - 46) / rows.length;
  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="chart-svg residual" role="img" aria-label="工程数据残差柱状图">
      <line x1="28" y1={base} x2={width - 14} y2={base} />
      {rows.map((row, index) => {
        const h = (Math.abs(row.residualUmS) / maxAbs) * (height / 2 - 18);
        const x = 32 + index * step;
        const y = row.residualUmS >= 0 ? base - h : base;
        return <rect key={row.index} x={x} y={y} width={Math.max(4, step - 4)} height={h} className={row.residualUmS >= 0 ? 'bar-pos' : 'bar-neg'} />;
      })}
      <text x="32" y="14">residual</text>
    </svg>
  );
}

function Metric({ label, value, unit }) {
  return (
    <div className="metric">
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{unit}</small>
    </div>
  );
}

function IconButton({ children, label, onClick }) {
  return (
    <button className="icon-button" onClick={onClick} title={label} type="button" aria-label={label}>
      {children}
    </button>
  );
}

function ChartPanel({ title, subtitle, children }) {
  return (
    <section className="chart-panel">
      <div>
        <h3>{title}</h3>
        <p>{subtitle}</p>
      </div>
      {children}
    </section>
  );
}

function CalibrationChart({ points }) {
  const width = 320;
  const height = 170;
  const xs = points.map((p) => p.cosTheta);
  const ys = points.map((p) => p.velocityUmS);
  const minX = Math.min(...xs) - 0.02;
  const maxX = Math.max(...xs) + 0.02;
  const maxY = Math.max(...ys, ...points.map((p) => p.predictedUmS)) + 2;
  const mapX = (x) => 34 + ((x - minX) / (maxX - minX)) * (width - 58);
  const mapY = (y) => height - 26 - (y / maxY) * (height - 50);
  const predicted = points.map((p) => `${mapX(p.cosTheta)},${mapY(p.predictedUmS)}`).join(' ');
  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="chart-svg" role="img" aria-label="速度接触角校准图">
      <line x1="34" y1="12" x2="34" y2={height - 26} />
      <line x1="34" y1={height - 26} x2={width - 18} y2={height - 26} />
      <polyline points={predicted} className="fit-line" />
      {points.map((p) => (
        <circle key={`${p.contactAngleDeg}-${p.timeS}`} cx={mapX(p.cosTheta)} cy={mapY(p.velocityUmS)} r="4.4" />
      ))}
      <text x="36" y="18">v um/s</text>
      <text x={width - 86} y={height - 6}>cos(theta)</text>
    </svg>
  );
}

function HistoryChart({ history }) {
  const width = 320;
  const height = 148;
  if (history.length < 2) {
    return <div className="empty-chart">按 Run 开始生成时间序列</div>;
  }
  const maxT = Math.max(...history.map((p) => p.t), 1);
  const maxV = Math.max(...history.map((p) => p.velocity), 1);
  const maxA = Math.max(...history.map((p) => p.aperture), 1);
  const lineV = history.map((p) => `${28 + (p.t / maxT) * (width - 44)},${height - 22 - (p.velocity / maxV) * 94}`).join(' ');
  const lineA = history.map((p) => `${28 + (p.t / maxT) * (width - 44)},${height - 22 - (p.aperture / maxA) * 94}`).join(' ');
  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="chart-svg history" role="img" aria-label="运行历史图">
      <line x1="28" y1="14" x2="28" y2={height - 22} />
      <line x1="28" y1={height - 22} x2={width - 16} y2={height - 22} />
      <polyline points={lineA} className="aperture-line" />
      <polyline points={lineV} className="velocity-line" />
      <text x="36" y="22">velocity / aperture</text>
    </svg>
  );
}

function SystemSchematic({ params }) {
  return (
    <section className="system-panel">
      <div>
        <h3>实验系统复现</h3>
        <p>PDMS-like silicone cell, screw grip, syringe pump, microscope</p>
      </div>
      <div className="schematic" aria-label="实验系统示意">
        <div className="pump">NE-1000<br />1 mL</div>
        <div className="tube" />
        <div className="cell">
          <span className="port left" />
          <span className="fracture-line" />
          <span className="port right" />
        </div>
        <div className="backpressure">{params.flowControl.backPressurePsi.toFixed(1)} psi</div>
        <div className="screw">screw<br />grip</div>
      </div>
    </section>
  );
}

function drawMicroscope(canvas, params, profile, preview) {
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const { width, height } = canvas;
  ctx.clearRect(0, 0, width, height);
  const padX = 68;
  const midY = height / 2;
  const scaleX = (width - padX * 2) / (profile.length - 1);
  const scaleA = 1.15;
  ctx.fillStyle = '#f8f6f1';
  ctx.fillRect(0, 0, width, height);
  drawGrid(ctx, width, height);

  const top = [];
  const bottom = [];
  profile.forEach((p, i) => {
    const x = padX + i * scaleX;
    const texture = Math.sin(i * 0.47) * 4 + Math.sin(i * 0.13) * 6;
    top.push([x, midY - p.aperture * scaleA - 18 + texture]);
    bottom.push([x, midY + p.aperture * scaleA + 18 - texture * 0.55]);
  });

  ctx.fillStyle = '#d8d0c3';
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.lineTo(width, 0);
  top.slice().reverse().forEach(([x, y]) => ctx.lineTo(x, y));
  ctx.closePath();
  ctx.fill();
  ctx.beginPath();
  ctx.moveTo(0, height);
  ctx.lineTo(width, height);
  bottom.slice().reverse().forEach(([x, y]) => ctx.lineTo(x, y));
  ctx.closePath();
  ctx.fill();

  const frontX = padX + (preview.frontUm / params.geometry.fractureLengthUm) * (width - padX * 2);
  for (let i = 0; i < profile.length - 1; i += 1) {
    const x0 = padX + i * scaleX;
    const x1 = padX + (i + 1) * scaleX + 1;
    const y0 = top[i][1];
    const y1 = bottom[i][1];
    const waterLeft = params.flowControl.mode !== 'oilDriveWater';
    const isWater = waterLeft ? x0 < frontX : x0 > frontX;
    ctx.fillStyle = isWater ? 'rgba(204, 54, 64, 0.78)' : 'rgba(232, 170, 71, 0.82)';
    ctx.fillRect(x0, y0, x1 - x0, y1 - y0);
    const heat = (profile[i].aperture - params.geometry.apertureMinUm) /
      Math.max(1, params.geometry.apertureMaxUm - params.geometry.apertureMinUm);
    ctx.fillStyle = `rgba(26, 112, 184, ${0.09 + heat * 0.22})`;
    ctx.fillRect(x0, y0, x1 - x0, y1 - y0);
    if (profile[i].patch && i % 9 < 4) {
      ctx.fillStyle = 'rgba(94, 70, 34, 0.38)';
      ctx.beginPath();
      ctx.ellipse(x0 + 8, y0 + 9, 12, 4, 0, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  ctx.strokeStyle = '#5e554a';
  ctx.lineWidth = 2;
  drawPolyline(ctx, top);
  drawPolyline(ctx, bottom);
  ctx.strokeStyle = '#19313f';
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(frontX, top[Math.min(profile.length - 1, Math.max(0, Math.floor((frontX - padX) / scaleX)))]?.[1] ?? midY - 80);
  ctx.lineTo(frontX, bottom[Math.min(profile.length - 1, Math.max(0, Math.floor((frontX - padX) / scaleX)))]?.[1] ?? midY + 80);
  ctx.stroke();

  drawPort(ctx, padX - 30, midY, '#cc3640');
  drawPort(ctx, width - padX + 30, midY, '#e8aa47');
  ctx.fillStyle = '#24333b';
  ctx.font = '600 18px Inter, system-ui, sans-serif';
  ctx.fillText(`${params.flowControl.flowRateUlMin.toFixed(1)} uL/min`, padX - 34, 54);
  ctx.fillText(`${params.flowControl.backPressurePsi.toFixed(1)} psi`, width - padX - 58, 54);
  ctx.font = '500 15px Inter, system-ui, sans-serif';
  ctx.fillText(`contact angle ${params.wettability.meanContactAngleDeg.toFixed(0)} deg`, padX, height - 38);
  ctx.fillText(`effective sigma ${params.fluids.interfacialTensionMnM.toFixed(5)} mN/m`, width - padX - 258, height - 38);
}

function drawGrid(ctx, width, height) {
  ctx.strokeStyle = 'rgba(51, 67, 77, 0.08)';
  ctx.lineWidth = 1;
  for (let x = 40; x < width; x += 40) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, height);
    ctx.stroke();
  }
  for (let y = 40; y < height; y += 40) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(width, y);
    ctx.stroke();
  }
}

function drawPolyline(ctx, points) {
  ctx.beginPath();
  points.forEach(([x, y], index) => {
    if (index === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();
}

function drawPort(ctx, x, y, color) {
  ctx.fillStyle = '#f7f9fb';
  ctx.strokeStyle = '#25343d';
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.arc(x, y, 24, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.arc(x, y, 10, 0, Math.PI * 2);
  ctx.fill();
}

function meanAperture(profile) {
  return profile.reduce((sum, point) => sum + point.aperture, 0) / profile.length;
}

function PlayIcon() {
  return <svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z" /></svg>;
}

function PauseIcon() {
  return <svg viewBox="0 0 24 24"><path d="M7 5h4v14H7zM13 5h4v14h-4z" /></svg>;
}

function ResetIcon() {
  return <svg viewBox="0 0 24 24"><path d="M12 5a7 7 0 1 1-6.2 3.8H3L7 5l4 3.8H8.3A4.7 4.7 0 1 0 12 7.3z" /></svg>;
}
