import defaultParams from '../config/default-params.json';

export const experimentModes = [
  { id: 'waterDriveOil', label: '水驱油', short: 'Water drive' },
  { id: 'oilDriveWater', label: '油驱水', short: 'Oil drive' },
  { id: 'spontaneousImbibition', label: '自发吸入', short: 'Spontaneous Imbibition' },
  { id: 'pressurizedDeformation', label: '加压变形', short: 'Pressurized deformation' },
];

export function cloneDefaults() {
  return JSON.parse(JSON.stringify(defaultParams));
}

export function setDeepValue(source, path, value) {
  const next = JSON.parse(JSON.stringify(source));
  const keys = path.split('.');
  let cursor = next;
  for (let i = 0; i < keys.length - 1; i += 1) cursor = cursor[keys[i]];
  cursor[keys.at(-1)] = value;
  return next;
}

function rand(seed) {
  let t = seed + 0x6d2b79f5;
  t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}

function smoothNoise(i, seed) {
  const a = rand(seed + i * 17);
  const b = rand(seed + (i - 1) * 17);
  const c = rand(seed + (i + 1) * 17);
  const d = rand(seed + (i + 5) * 31);
  return (a * 0.45 + b * 0.2 + c * 0.2 + d * 0.15 - 0.5) * 2;
}

export function fractureProfile(params, samples = 180) {
  const { geometry, wettability, deformation, flowControl } = params;
  const pressure = flowControl.mode === 'pressurizedDeformation' ? flowControl.backPressurePsi : 0;
  const deformationDelta = deformation.enabled
    ? deformation.complianceUmPerPsi * Math.max(0, pressure - deformation.externalPressurePsi)
    : 0;
  const profile = [];
  for (let i = 0; i < samples; i += 1) {
    const x = i / Math.max(1, samples - 1);
    const rough =
      smoothNoise(i, geometry.seed) * geometry.roughnessAmplitudeUm * 0.55 +
      Math.sin(x * Math.PI * 7.5 + 0.6) * geometry.roughnessAmplitudeUm * 0.28 +
      Math.sin(x * Math.PI * 19.0) * geometry.roughnessAmplitudeUm * 0.12;
    const aperture = clamp(
      geometry.meanApertureUm + rough + deformationDelta,
      deformation.minApertureUm,
      deformation.maxApertureUm,
    );
    const contactPatch = smoothNoise(i, geometry.seed + 801);
    const patchShift = contactPatch > 1 - wettability.mineralPatchFraction * 2 ? 22 : 0;
    const angle = clamp(
      wettability.meanContactAngleDeg +
        smoothNoise(i, geometry.seed + 245) * wettability.contactAngleStdDeg +
        patchShift,
      wettability.minContactAngleDeg,
      wettability.maxContactAngleDeg,
    );
    profile.push({ x, aperture, angle, patch: patchShift > 0 });
  }
  return profile;
}

export function washburnVelocityUmS(params, angleDeg = params.wettability.meanContactAngleDeg) {
  const r = (params.geometry.meanApertureUm / 2) * 1e-6;
  const sigma = params.fluids.interfacialTensionMnM * 1e-3;
  const mu = params.fluids.waterViscosityCp * 1e-3;
  const l = params.flowControl.sectionLengthUm * 1e-6;
  const correctedAngle = angleDeg + (params.wettability.calibratedContactAngleBiasDeg ?? 0);
  const cosTheta = Math.max(0, Math.cos((correctedAngle * Math.PI) / 180));
  return (r * sigma * cosTheta) / (4 * mu * l) * 1e6;
}

export function previewVelocity(params) {
  const base = washburnVelocityUmS(params);
  const flowBoost = params.flowControl.flowRateUlMin * 2.2;
  const pressureBoost = params.flowControl.backPressurePsi * 1.4;
  if (params.flowControl.mode === 'spontaneousImbibition') return base;
  if (params.flowControl.mode === 'pressurizedDeformation') return base + pressureBoost + flowBoost * 0.4;
  if (params.flowControl.mode === 'oilDriveWater') return Math.max(0.8, flowBoost * 1.6 - base * 0.2);
  return base + flowBoost;
}

export function simulatePreview(params, elapsedS, previous = []) {
  const velocity = previewVelocity(params);
  const length = params.geometry.fractureLengthUm;
  const frontUm = clamp(velocity * elapsedS, 0, length);
  const saturation = clamp(frontUm / length, 0, 1);
  const history = [
    ...previous.slice(-90),
    {
      t: elapsedS,
      velocity,
      frontUm,
      saturation,
      aperture: mean(fractureProfile(params, 96).map((p) => p.aperture)),
    },
  ];
  return { velocity, frontUm, saturation, history };
}

export function paperFitPoints(params) {
  return params.paperCalibration.spontaneousImbibition.map((row) => ({
    ...row,
    predictedUmS: washburnVelocityUmS(params, row.contactAngleDeg),
    cosTheta: Math.cos((row.contactAngleDeg * Math.PI) / 180),
  }));
}

export function commandForPython() {
  return 'python -m simulator.run_simulation --params config/default-params.json --out outputs/demo --steps 300';
}

export function engineeringReportCommand() {
  return 'python -m simulator.engineering_report --data data/example-engineering-data.csv --params config/default-params.json --out outputs/engineering-report';
}

export async function parseEngineeringFile(file) {
  const text = await file.text();
  if (file.name.toLowerCase().endsWith('.json')) {
    const parsed = JSON.parse(text);
    const rows = Array.isArray(parsed) ? parsed : parsed.rows;
    if (!Array.isArray(rows)) throw new Error('JSON must be an array or an object with a rows array.');
    return normalizeEngineeringRows(rows);
  }
  return normalizeEngineeringRows(parseCsv(text));
}

export function buildEngineeringReport(rows, params) {
  const usable = rows.filter((row) => Number.isFinite(row.contactAngleDeg) && Number.isFinite(row.velocityUmS));
  const withPredictions = usable.map((row, index) => {
    const predictedUmS = washburnVelocityUmS(params, row.contactAngleDeg);
    return {
      ...row,
      index,
      predictedUmS,
      residualUmS: predictedUmS - row.velocityUmS,
    };
  });
  const velocities = withPredictions.map((row) => row.velocityUmS);
  const residuals = withPredictions.map((row) => row.residualUmS);
  const rmse = Math.sqrt(mean(residuals.map((value) => value * value)));
  const mae = mean(residuals.map((value) => Math.abs(value)));
  const apertureRows = rows.filter((row) => Number.isFinite(row.apertureUm));
  const pressureRows = rows.filter((row) => Number.isFinite(row.pressurePsi));
  return {
    rows: withPredictions,
    rowCount: rows.length,
    usableCount: usable.length,
    rmse,
    mae,
    meanVelocity: mean(velocities),
    minVelocity: Math.min(...velocities),
    maxVelocity: Math.max(...velocities),
    meanAperture: mean(apertureRows.map((row) => row.apertureUm)),
    meanPressure: mean(pressureRows.map((row) => row.pressurePsi)),
    recommendations: engineeringRecommendations(withPredictions, rows),
  };
}

function engineeringRecommendations(rows, rawRows) {
  const recs = [];
  if (!rows.length) {
    return ['No rows with contactAngleDeg and velocityUmS were found. Upload measured contact angle and velocity columns first.'];
  }
  const mae = mean(rows.map((row) => Math.abs(row.residualUmS)));
  if (mae > 3) {
    recs.push('Residuals are high; recalibrate effective interfacial tension or contact-angle bias with this dataset.');
  } else {
    recs.push('Residuals are within the current teaching-model range; this dataset is suitable for trend comparison.');
  }
  if (!rawRows.some((row) => Number.isFinite(row.apertureUm))) {
    recs.push('Add apertureUm if this dataset is intended for engineering deformation or conductivity analysis.');
  }
  if (!rawRows.some((row) => Number.isFinite(row.pressurePsi))) {
    recs.push('Add pressurePsi/backPressurePsi to support pressure-aperture calibration.');
  }
  return recs;
}

function parseCsv(text) {
  const lines = text.split(/\r?\n/).filter((line) => line.trim());
  if (lines.length < 2) return [];
  const headers = splitCsvLine(lines[0]).map((header) => header.trim());
  return lines.slice(1).map((line) => {
    const values = splitCsvLine(line);
    const row = {};
    headers.forEach((header, index) => {
      row[header] = values[index] ?? '';
    });
    return row;
  });
}

function splitCsvLine(line) {
  const values = [];
  let current = '';
  let quoted = false;
  for (let i = 0; i < line.length; i += 1) {
    const char = line[i];
    if (char === '"') {
      quoted = !quoted;
    } else if (char === ',' && !quoted) {
      values.push(current);
      current = '';
    } else {
      current += char;
    }
  }
  values.push(current);
  return values;
}

function normalizeEngineeringRows(rows) {
  return rows.map((row) => ({
    sampleId: String(row.sampleId ?? row.sample_id ?? row.id ?? ''),
    contactAngleDeg: numberFrom(row.contactAngleDeg ?? row.contact_angle_deg ?? row.theta_deg ?? row.theta),
    velocityUmS: numberFrom(row.velocityUmS ?? row.velocity_um_s ?? row.velocity ?? row.front_velocity_um_s),
    apertureUm: numberFrom(row.apertureUm ?? row.aperture_um ?? row.mean_aperture_um),
    pressurePsi: numberFrom(row.pressurePsi ?? row.pressure_psi ?? row.backPressurePsi ?? row.back_pressure_psi),
    flowRateUlMin: numberFrom(row.flowRateUlMin ?? row.flow_rate_ul_min ?? row.flowrate_ul_min),
    note: String(row.note ?? ''),
  }));
}

function numberFrom(value) {
  if (value === null || value === undefined || value === '') return NaN;
  const number = Number(String(value).replace(/[^\d.+-eE]/g, ''));
  return Number.isFinite(number) ? number : NaN;
}

export function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

export function mean(values) {
  if (!values.length) return 0;
  return values.reduce((sum, value) => sum + value, 0) / values.length;
}
