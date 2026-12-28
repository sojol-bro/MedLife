import { useEffect, useState } from "react";
import { ArrowUp, ArrowDown, CheckCircle2, RefreshCw } from "lucide-react";

type Row = Record<string, unknown>;
type Kind = "pages" | "sections" | "faqs" | "announcements" | "menu" | "media";
type Field = { name: string; label: string; type?: string; required?: boolean };
const fields: Record<Kind, Field[]> = {
  media: [],
  pages: [
    { name: "title", label: "Page title", required: true },
    { name: "slug", label: "URL slug", required: true },
    { name: "seo_title", label: "Search title" },
    { name: "seo_description", label: "Search description", type: "textarea" },
    { name: "status", label: "Status", type: "status" },
  ],
  sections: [
    { name: "page", label: "Page ID", type: "number", required: true },
    { name: "section_key", label: "Section key", required: true },
    { name: "heading", label: "Heading" },
    { name: "body", label: "Body", type: "textarea" },
    { name: "settings", label: "Settings JSON", type: "textarea" },
    { name: "sort_order", label: "Display order", type: "number" },
    { name: "is_published", label: "Published", type: "checkbox" },
  ],
  faqs: [
    { name: "question", label: "Question", required: true },
    { name: "answer", label: "Answer", type: "textarea", required: true },
    { name: "category", label: "Category" },
    { name: "sort_order", label: "Display order", type: "number" },
    { name: "is_published", label: "Published", type: "checkbox" },
  ],
  announcements: [
    { name: "title", label: "Title", required: true },
    { name: "message", label: "Message", type: "textarea", required: true },
    { name: "status", label: "Status", type: "status" },
    { name: "starts_at", label: "Starts in Bangladesh", type: "datetime-local" },
    { name: "ends_at", label: "Ends in Bangladesh", type: "datetime-local" },
  ],
  menu: [
    { name: "label", label: "Menu label", required: true },
    { name: "href", label: "Link", required: true },
    { name: "parent", label: "Parent item ID", type: "number" },
    { name: "sort_order", label: "Display order", type: "number" },
    { name: "is_published", label: "Published", type: "checkbox" },
  ],
};
const names: Record<Kind, string> = { pages: "Pages", sections: "Sections", faqs: "FAQs", announcements: "Announcements", menu: "Mega Menu", media: "Media" };
const kinds = Object.keys(names) as Kind[];

export default function Cms({ csrf }: { csrf: string }) {
  const [kind, setKind] = useState<Kind>("pages");
  const [rows, setRows] = useState<Row[]>([]);
  const [count, setCount] = useState(0);
  const [offset, setOffset] = useState(0);
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [item, setItem] = useState<Row | null>(null);
  const [draft, setDraft] = useState<Row>({ status: "draft", sort_order: 0, is_published: false, settings: "{}" });
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState(false);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [media, setMedia] = useState<Row[]>([]);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [alt, setAlt] = useState("");

  async function request(path: string, method = "GET", body?: object) {
    const response = await fetch("/api/cms/" + path, {
      method,
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
      body: body && JSON.stringify(body),
    });
    const data = response.status === 204 ? {} : await response.json();
    if (!response.ok) throw Error(typeof data.detail === "string" ? data.detail : JSON.stringify(data));
    return data;
  }
  async function load() {
    setLoading(true);
    try {
      const params = new URLSearchParams({ offset: String(offset), q: query, status });
      const data = await request(kind + "/?" + params);
      setRows(data.results);
      setCount(data.count);
      setError("");
    } catch (e) { setError((e as Error).message); }
    finally { setLoading(false); }
  }
  useEffect(() => { load(); }, [kind, offset, query, status]);
  useEffect(() => {
    if (kind !== "media") return;
    request("media/?q=" + encodeURIComponent(query)).then(setMedia).catch(e => setError(e.message));
  }, [kind, query, success]);
  useEffect(() => {
    Promise.all(["draft", "published", "archived"].map(async state => {
      const data = await request("pages/?status=" + state);
      return [state, data.count] as const;
    })).then(values => setCounts(Object.fromEntries(values))).catch(() => {});
  }, [kind, success]);

  function edit(row: Row | null) {
    setItem(row);
    setDraft(row ? { ...row, settings: row.settings ? JSON.stringify(row.settings, null, 2) : "{}" } : { status: "draft", sort_order: 0, is_published: false, settings: "{}" });
    setError(""); setPreview(false);
  }
  async function save(event: React.FormEvent) {
    event.preventDefault();
    if (busy) return;
    const data: Row = {};
    try {
      for (const field of fields[kind]) {
        const value = draft[field.name];
        data[field.name] = field.name === "settings" ? JSON.parse(String(value || "{}"))
          : field.type === "number" ? (value === "" || value == null ? null : Number(value))
          : field.type === "checkbox" ? Boolean(value)
          : field.type === "datetime-local" ? (value ? new Date(String(value) + "+06:00").toISOString() : null)
          : value || (field.required ? "" : null);
      }
      if (kind === "announcements" && data.starts_at && data.ends_at && String(data.ends_at) <= String(data.starts_at)) throw Error("End time must follow start time.");
      if ((kind === "pages" || kind === "announcements") && data.status === "published" && item?.status !== "published") {
        if (!window.confirm("Publish this content to the public site?")) return;
        data.confirm_publish = true;
      }
      if ((kind === "sections" || kind === "faqs" || kind === "menu") && data.is_published && !item?.is_published) {
        if (!window.confirm("Publish this content to the public site?")) return;
        data.confirm_publish = true;
      }
      setBusy(true); setError("");
      await request(kind + "/" + (item?.id ? item.id + "/" : ""), item?.id ? "PUT" : "POST", { ...data, updated_at: item?.updated_at });
      setSuccess("Content saved."); edit(null); await load();
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  async function remove(row: Row) {
    if (!window.confirm("Delete this item permanently? Archive it instead if you may need it later.")) return;
    setBusy(true);
    try { await request(kind + "/" + row.id + "/", "DELETE", { updated_at: row.updated_at }); setSuccess("Item deleted."); await load(); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  async function reorder(row: Row, amount: number) {
    setBusy(true);
    try {
      await request(kind + "/" + row.id + "/", "PUT", { sort_order: Math.max(0, Number(row.sort_order || 0) + amount), updated_at: row.updated_at });
      await load();
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  async function upload(event: React.FormEvent) {
    event.preventDefault();
    if (!uploadFile || busy) return;
    setBusy(true); setError("");
    const data = new FormData(); data.append("file", uploadFile); data.append("alt_text", alt);
    try {
      const response = await fetch("/api/cms/media/", { method: "POST", headers: { "X-CSRFToken": csrf }, body: data });
      const body = await response.json();
      if (!response.ok) throw Error(typeof body.detail === "string" ? body.detail : JSON.stringify(body));
      setSuccess("Image uploaded."); setUploadFile(null); setAlt("");
      setMedia(await request("media/"));
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  async function removeMedia(row: Row) {
    if (!window.confirm("Remove this image from the public media library?")) return;
    setBusy(true);
    try { await request("media/" + row.id + "/", "DELETE"); setSuccess("Media removed."); setMedia(await request("media/")); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  return <main className="wrap blockSpace cmsPortal">
    <div className="row"><div><div className="eyebrow">Administration</div><h1>Content management</h1></div><button className="link" onClick={load}><RefreshCw size={16} /> Refresh</button></div>
    <div className="cards">{["draft", "published", "archived"].map(state => <article key={state}><strong>{counts[state] ?? "—"}</strong><p>{state} pages</p></article>)}</div>
    <nav className="cmsTabs" aria-label="CMS sections">{kinds.map(k => <button key={k} className={k === kind ? "active" : ""} onClick={() => { setKind(k); setOffset(0); setStatus(""); edit(null); }}>{names[k]}</button>)}</nav>
    <div className="tools"><label>Search<input type="search" value={query} onChange={e => { setQuery(e.target.value); setOffset(0); }} /></label><label>Status<select value={status} onChange={e => { setStatus(e.target.value); setOffset(0); }}><option value="">All</option><option value="draft">Draft</option><option value="published">Published</option><option value="archived">Archived</option></select></label></div>
    {error && <p className="warning" role="alert">{error}</p>}{success && <p className="saved" role="status">{success}</p>}
    {kind === "media" && <div className="cmsLayout"><section><h2>Public media library</h2>{media.length === 0 && <p>No images match this search.</p>}{media.map(row => <article key={String(row.id)} className="cmsRow"><div>{Boolean(row.url) && <img src={String(row.url)} alt={String(row.alt_text || "")} width="120" />}<strong>{String(row.alt_text)}</strong><small>{String(row.bucket_name)} / {String(row.storage_path)} · {String(row.mime_type)} · {String(row.file_size_bytes)} bytes</small></div><button className="link" disabled={busy} onClick={() => removeMedia(row)}>Remove</button></article>)}</section><section className="box"><h2>Upload image</h2><form onSubmit={upload}><label>Image file<input type="file" accept="image/jpeg,image/png,image/webp" required onChange={e => setUploadFile(e.target.files?.[0] || null)} /></label><label>Alt text<input required maxLength={250} value={alt} onChange={e => setAlt(e.target.value)} /></label><button className="btn" disabled={busy}>{busy ? "Uploading…" : "Upload"}</button></form></section></div>}
    {kind !== "media" &&
    <div className="cmsLayout"><section><div className="row"><h2>{names[kind]}</h2><button className="btn" onClick={() => edit(null)}>New {names[kind].slice(0, -1)}</button></div>
      {loading ? <p>Loading content…</p> : rows.length === 0 ? <p>No content matches this search.</p> : rows.map(row => <article key={String(row.id)} className="cmsRow"><div><strong>{String(row.title || row.heading || row.question || row.label || row.section_key)}</strong><small>{String(row.status || (row.is_published ? "published" : "draft"))} · #{String(row.id)}</small></div><div className="row"><button className="link" onClick={() => edit(row)}>Edit</button>{"sort_order" in row && <><button aria-label="Move earlier" disabled={busy} onClick={() => reorder(row, -1)}><ArrowUp size={17} /></button><button aria-label="Move later" disabled={busy} onClick={() => reorder(row, 1)}><ArrowDown size={17} /></button></>}<button className="link" disabled={busy} onClick={() => remove(row)}>Delete</button></div></article>)}
      <div className="row"><button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 25))}>Previous</button><span>{count ? offset + 1 : 0}–{Math.min(offset + 25, count)} of {count}</span><button disabled={offset + 25 >= count} onClick={() => setOffset(offset + 25)}>Next</button></div>
    </section><section className="box"><h2>{item ? "Edit" : "Create"} {names[kind]}</h2><form onSubmit={save}>{fields[kind].map(field => <label key={field.name}>{field.label}{field.type === "textarea" ? <textarea value={String(draft[field.name] ?? "")} required={field.required} onChange={e => setDraft({ ...draft, [field.name]: e.target.value })} /> : field.type === "status" ? <select value={String(draft[field.name] ?? "draft")} onChange={e => setDraft({ ...draft, [field.name]: e.target.value })}><option value="draft">Draft</option><option value="published">Published</option><option value="archived">Archived</option></select> : <input type={field.type || "text"} required={field.required} checked={field.type === "checkbox" ? Boolean(draft[field.name]) : undefined} value={field.type === "checkbox" ? undefined : String(draft[field.name] ?? "")} onChange={e => setDraft({ ...draft, [field.name]: field.type === "checkbox" ? e.target.checked : e.target.value })} />}</label>)}<div className="row"><button type="button" className="link" onClick={() => setPreview(!preview)}>Preview</button><button className="btn" disabled={busy}>{busy ? "Saving…" : "Save"}</button></div></form>
      {preview && <article className="cmsPreview"><CheckCircle2 size={18} /><h3>{String(draft.title || draft.heading || draft.question || draft.label || "Preview")}</h3><p>{String(draft.body || draft.answer || draft.message || draft.seo_description || "")}</p></article>}</section></div>}
  </main>;
}
