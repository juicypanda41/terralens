import { useEffect, useRef, useState } from "react";
import { AnimatePresence, m, useReducedMotion } from "framer-motion";
import {
  ArrowRight,
  Check,
  ChevronDown,
  Image as ImageIcon,
  Layers3,
  LoaderCircle,
  Replace,
  Upload,
  X,
} from "lucide-react";

const SAMPLES = [
  ["Forest", "/static/demo/forest-1.jpg"],
  ["River", "/static/demo/river-5.jpg"],
  ["Residential", "/static/demo/residential-1.jpg"],
  ["Annual crop", "/static/demo/annualcrop-1.jpg"],
];

const PUBLIC_LIMITATIONS = [
  "TerraLens interprets the image as a whole; it does not draw legal or cadastral boundaries.",
  "Visual conditions, location, and image quality can change the strength of a reading.",
  "Compare mode requires aligned views of the same place and should be treated as an investigative signal.",
];

const appear = {
  hidden: { opacity: 0, y: 10 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.32, ease: [0.22, 1, 0.36, 1] } },
};

const stateMotion = {
  initial: { opacity: 0, y: 8 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.24, ease: "easeOut" } },
  exit: { opacity: 0, transition: { duration: 0.14, ease: "easeIn" } },
};

const cleanLabel = (value = "") => value.replace(/([a-z])([A-Z])/g, "$1 $2");

async function postImages(url, fields) {
  const body = new FormData();
  Object.entries(fields).forEach(([key, value]) => body.append(key, value));
  const response = await fetch(url, { method: "POST", body });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || "Analysis failed.");
  return payload;
}

function FileWell({ file, onFile, label, compact = false }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const preview = file ? URL.createObjectURL(file) : null;

  useEffect(() => () => preview && URL.revokeObjectURL(preview), [preview]);

  const accept = (candidate) => {
    if (candidate?.type.startsWith("image/")) onFile(candidate);
  };

  return (
    <div
      className={`file-well ${compact ? "is-compact" : ""} ${file ? "has-file" : ""} ${dragging ? "is-dragging" : ""}`}
      onDragEnter={(event) => { event.preventDefault(); setDragging(true); }}
      onDragOver={(event) => event.preventDefault()}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => { event.preventDefault(); setDragging(false); accept(event.dataTransfer.files[0]); }}
    >
      <input
        ref={inputRef}
        className="sr-only"
        type="file"
        accept="image/png,image/jpeg,image/webp"
        onChange={(event) => accept(event.target.files[0])}
        aria-label={`Upload ${label} satellite image`}
      />
      {file ? (
        <>
          <img src={preview} alt={`${label} satellite preview`} />
          <div className="file-meta">
            <span>{label}</span>
            <strong>{file.name}</strong>
          </div>
          <button className="replace-button" type="button" onClick={() => inputRef.current?.click()}>
            <Replace size={16} aria-hidden="true" /> Replace
          </button>
          <button className="remove-button" type="button" onClick={() => onFile(null)} aria-label={`Remove ${label} image`}>
            <X size={18} aria-hidden="true" />
          </button>
        </>
      ) : (
        <button className="well-prompt" type="button" onClick={() => inputRef.current?.click()}>
          <span className="upload-mark"><Upload size={20} aria-hidden="true" /></span>
          <span><strong>{label}</strong><small>Drop an image or choose a file</small></span>
        </button>
      )}
    </div>
  );
}

function LoadingState({ compare }) {
  return (
    <div className="loading-state" role="status" aria-live="polite">
      <LoaderCircle className="spinner" size={22} aria-hidden="true" />
      <div><strong>{compare ? "Comparing images" : "Reviewing image"}</strong><span>This may take a few seconds.</span></div>
    </div>
  );
}

function EmptyResult({ mode }) {
  return (
    <div className="result-empty">
      <span className="index">03</span>
      <div>
        <ImageIcon size={20} aria-hidden="true" />
        <h3>{mode === "analyze" ? "No image selected" : "Add a before and after image"}</h3>
        <p>{mode === "analyze" ? "Upload an overhead image to review its likely land cover." : "Use two aligned views of the same location."}</p>
      </div>
    </div>
  );
}

function AnalysisResult({ data }) {
  const primary = data.predictions[0];
  return (
    <div className="analysis-result">
      <div className="result-title">
        <div><span>Primary interpretation</span><h2>{cleanLabel(primary.label)}</h2></div>
        <div className={`confidence ${data.confidence_tone}`}><Check size={15} aria-hidden="true" />{data.confidence_state}</div>
      </div>
      <div className="evidence-grid">
        <figure className="heatmap">
          <img src={data.heatmap} alt="Image overlay highlighting the areas used in the land-cover review" />
          <figcaption>Review overlay</figcaption>
        </figure>
        <div className="prediction-list" aria-label="Top classifications">
          {data.predictions.map((item, index) => (
            <div className="prediction" key={item.label}>
              <div><span>{String(index + 1).padStart(2, "0")} · {cleanLabel(item.label)}</span><strong>{item.probability}%</strong></div>
              <div className="probability"><i style={{ transform: `scaleX(${item.probability / 100})` }} /></div>
            </div>
          ))}
          <div className="uncertainty"><span>Uncertainty</span><strong>{data.uncertainty}%</strong></div>
        </div>
      </div>
      <div className="nearest">
        <span>Similar scenes</span>
        <div>{data.similar.map((item) => (
          <figure key={`${item.url}-${item.label}`}><img src={item.url} alt={`${cleanLabel(item.label)} reference`} loading="lazy" /><figcaption>{cleanLabel(item.label)} · {item.similarity}%</figcaption></figure>
        ))}</div>
      </div>
      <p className="disclaimer">{data.disclaimer}</p>
    </div>
  );
}

function CompareResult({ data }) {
  return (
    <div className="compare-result">
      <div className="compare-summary">
        <div><span>Before</span><strong>{cleanLabel(data.before.predictions[0].label)}</strong><small>{data.before.predictions[0].probability}% confidence</small></div>
        <div className="score"><strong>{Math.round(data.change_score)}</strong><span>change score</span></div>
        <div><span>After</span><strong>{cleanLabel(data.after.predictions[0].label)}</strong><small>{data.after.predictions[0].probability}% confidence</small></div>
      </div>
      <figure className="difference-map"><img src={data.difference_map} alt="Visual difference map between the before and after images" /><figcaption><span className={`status-dot ${data.status_tone}`} />{data.status} · {data.transition}</figcaption></figure>
      <p className="disclaimer">{data.disclaimer}</p>
    </div>
  );
}

export default function App() {
  const reduceMotion = useReducedMotion();
  const [mode, setMode] = useState("analyze");
  const [image, setImage] = useState(null);
  const [before, setBefore] = useState(null);
  const [after, setAfter] = useState(null);
  const [status, setStatus] = useState("idle");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const variants = reduceMotion ? { hidden: { opacity: 1 }, visible: { opacity: 1 } } : appear;
  const transitions = reduceMotion ? { initial: { opacity: 1 }, animate: { opacity: 1 }, exit: { opacity: 1 } } : stateMotion;

  const switchMode = (next) => { setMode(next); setStatus("idle"); setResult(null); setError(""); };

  const loadSample = async (name, url) => {
    const response = await fetch(url);
    const blob = await response.blob();
    setImage(new File([blob], `${name.toLowerCase().replace(" ", "-")}.jpg`, { type: "image/jpeg" }));
    setStatus("idle");
  };

  const run = async () => {
    setStatus("loading"); setError("");
    try {
      const payload = mode === "analyze"
        ? await postImages("/api/analyze", { image })
        : await postImages("/api/compare", { before, after });
      setResult(payload); setStatus("result");
    } catch (requestError) {
      setError(requestError.message); setStatus("error");
    }
  };

  const canRun = mode === "analyze" ? Boolean(image) : Boolean(before && after);

  return (
    <div className="site-shell">
      <header className="topbar">
        <a className="wordmark" href="#top" aria-label="TerraLens home"><span>TL</span> TerraLens</a>
        <div className="topbar-note">Environmental action tool</div>
      </header>

      <main id="top">
        <m.section className="hero" variants={variants} initial="hidden" animate="visible">
          <div className="eyebrow"><span>From imagery to action</span><span>Screen · Prioritize · Protect</span></div>
          <h1>Protect more land by knowing where to look first.</h1>
          <div className="hero-bottom">
            <p>TerraLens helps environmental teams spot potential land change sooner, focus limited resources on the strongest signals, and turn overhead imagery into informed action.</p>
            <a href="#workspace">Find where to act <ArrowRight size={17} aria-hidden="true" /></a>
          </div>
        </m.section>

        <section className="workspace" id="workspace" aria-labelledby="workspace-title">
          <div className="workspace-head">
            <div><span className="index">01</span><div><p>Workspace</p><h2 id="workspace-title">Land-cover review</h2></div></div>
            <div className="mode-switch" aria-label="Analysis mode">
              <button type="button" className={mode === "analyze" ? "active" : ""} onClick={() => switchMode("analyze")}><ImageIcon size={16} aria-hidden="true" />Analyze</button>
              <button type="button" className={mode === "compare" ? "active" : ""} onClick={() => switchMode("compare")}><Layers3 size={16} aria-hidden="true" />Compare</button>
            </div>
          </div>

          <div className="instrument">
            <div className="input-panel">
              <div className="panel-label"><span className="index">02</span><span>{mode === "analyze" ? "Source image" : "Image pair"}</span></div>
              {mode === "analyze" ? (
                <>
                  <FileWell file={image} onFile={(file) => { setImage(file); setStatus("idle"); }} label="Satellite image" />
                  <div className="samples"><span>Explore an example</span><div>{SAMPLES.map(([name, url]) => <button type="button" key={name} onClick={() => loadSample(name, url)}>{name}</button>)}</div></div>
                </>
              ) : (
                <div className="pair-wells"><FileWell compact file={before} onFile={(file) => { setBefore(file); setStatus("idle"); }} label="Before" /><FileWell compact file={after} onFile={(file) => { setAfter(file); setStatus("idle"); }} label="After" /></div>
              )}
              <m.button className="run-button" type="button" disabled={!canRun || status === "loading"} onClick={run} whileTap={reduceMotion ? undefined : { scale: 0.985 }}>
                {status === "loading" ? "Working…" : mode === "analyze" ? "Review image" : "Compare images"}<ArrowRight size={18} aria-hidden="true" />
              </m.button>
              <p className="input-note">JPG, PNG, or WebP · 8 MB maximum</p>
            </div>

            <div className="result-panel" aria-live="polite">
              <AnimatePresence mode="wait">
                <m.div key={`${mode}-${status}`} {...transitions}>
                  {status === "idle" && <EmptyResult mode={mode} />}
                  {status === "loading" && <LoadingState compare={mode === "compare"} />}
                  {status === "error" && <div className="error-state" role="alert"><strong>Analysis unavailable</strong><p>{error}</p><button type="button" onClick={run}>Try again</button></div>}
                  {status === "result" && mode === "analyze" && <AnalysisResult data={result} />}
                  {status === "result" && mode === "compare" && <CompareResult data={result} />}
                </m.div>
              </AnimatePresence>
            </div>
          </div>
        </section>

        <section className="method" aria-labelledby="method-title">
          <div className="method-intro"><span className="index">04</span><p>Notes</p><h2 id="method-title">Using the results</h2></div>
          <div className="method-copy">
            <p>Use TerraLens as a first-pass screening tool to surface likely land cover, compare possible change, and decide where expert review is needed next.</p>
            <details><summary>Important limitations <ChevronDown size={18} aria-hidden="true" /></summary><ul>{PUBLIC_LIMITATIONS.map((item) => <li key={item}>{item}</li>)}</ul></details>
          </div>
        </section>
      </main>

      <footer><span>TerraLens</span><span>Screening tool · Not an official land-use record</span></footer>
    </div>
  );
}
