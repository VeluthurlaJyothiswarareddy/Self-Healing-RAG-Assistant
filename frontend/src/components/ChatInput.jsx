import { useRef } from 'react';
import { PaperAirplaneIcon, PaperClipIcon } from '@heroicons/react/24/outline';

export default function ChatInput({ onSend, onUpload, disabled, documents }) {
  const inputRef = useRef(null);
  const fileRef = useRef(null);

  const handleSubmit = (e) => {
    e.preventDefault();
    const text = inputRef.current?.value?.trim();
    if (!text || disabled) return;
    onSend(text);
    inputRef.current.value = '';
  };

  const handleFile = (e) => {
    const file = e.target.files?.[0];
    if (file) onUpload(file);
    e.target.value = '';
  };

  return (
    <div className="border-t border-slate-800 bg-slate-900/80 backdrop-blur p-4">
      <form
        onSubmit={handleSubmit}
        className="max-w-4xl mx-auto rounded-2xl bg-slate-800 border border-slate-700 p-2 focus-within:ring-2 focus-within:ring-emerald-500"
      >
        {documents?.length > 0 && (
          <div className="flex flex-wrap gap-2 px-1 pt-1 pb-2">
            {documents.map((doc) => doc.imageUrl ? (
              <img
                key={doc.id}
                src={doc.imageUrl}
                alt={doc.file_name}
                title={doc.file_name}
                className="w-16 h-16 object-cover rounded-lg border border-slate-700"
              />
            ) : (
              <span
                key={doc.id}
                className="text-xs bg-slate-900 text-slate-300 px-2.5 py-1 rounded-full border border-slate-700 break-all"
              >
                {doc.file_name}
              </span>
            ))}
          </div>
        )}

        <div className="flex items-end gap-1">
          <button
            type="button"
            onClick={() => fileRef.current?.click()}
            disabled={disabled}
            aria-label="Attach a file"
            title="Attach a file"
            className="p-2.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-700 disabled:opacity-50 transition"
          >
            <PaperClipIcon className="w-5 h-5" />
          </button>
          <input ref={fileRef} type="file" className="hidden" onChange={handleFile} accept=".pdf,.docx,.txt,.csv,.xlsx,.md,.png,.jpg,.jpeg,.webp" />

          <textarea
            ref={inputRef}
            rows={1}
            placeholder="Ask a question..."
            disabled={disabled}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                handleSubmit(e);
              }
            }}
            className="flex-1 min-w-0 resize-none px-2 py-2 bg-transparent text-white placeholder-slate-500 focus:outline-none disabled:opacity-50"
          />

          <button
            type="submit"
            disabled={disabled}
            aria-label="Send"
            className="p-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white transition"
          >
            <PaperAirplaneIcon className="w-5 h-5" />
          </button>
        </div>
      </form>
    </div>
  );
}
