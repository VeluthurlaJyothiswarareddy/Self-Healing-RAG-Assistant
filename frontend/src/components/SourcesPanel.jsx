export default function SourcesPanel({ sources, confidence }) {
  if (!sources?.length && confidence == null) return null;

  return (
    <div className="mt-3 pt-3 border-t border-slate-600/50">
      {confidence != null && (
        <div className="flex items-center gap-2 mb-2">
          <span className="text-xs text-slate-400">Confidence:</span>
          <span
            className={`text-xs font-medium px-2 py-0.5 rounded-full ${
              confidence >= 80
                ? 'bg-emerald-900/50 text-emerald-400'
                : confidence >= 50
                  ? 'bg-yellow-900/50 text-yellow-400'
                  : 'bg-red-900/50 text-red-400'
            }`}
          >
            {Math.round(confidence)}%
          </span>
        </div>
      )}

      {sources?.length > 0 && (
        <div>
          <p className="text-xs text-slate-400 mb-1.5">Sources:</p>
          <div className="space-y-1.5">
            {sources.map((src, i) => (
              <div key={i} className="text-xs bg-slate-900/50 rounded-lg px-2.5 py-1.5">
                {src.url?.startsWith('http') ? (
                  <a href={src.url} target="_blank" rel="noreferrer" className="text-sky-400 font-medium hover:underline">
                    🌐 {src.source_file}
                  </a>
                ) : (
                  <span className="text-emerald-400 font-medium">{src.source_file}</span>
                )}
                {src.chunk_text && (
                  <p className="text-slate-500 mt-0.5 line-clamp-2">{src.chunk_text}</p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
