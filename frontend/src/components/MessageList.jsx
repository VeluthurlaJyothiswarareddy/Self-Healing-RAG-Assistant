import { useEffect, useRef } from 'react';
import { PaperClipIcon } from '@heroicons/react/24/outline';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import SourcesPanel from './SourcesPanel';

const markdownComponents = {
  h1: ({ children }) => (
    <h1 className="text-xl font-semibold text-white mt-4 mb-2 first:mt-0">{children}</h1>
  ),
  h2: ({ children }) => (
    <h2 className="text-lg font-semibold text-white mt-4 mb-2 first:mt-0 border-b border-slate-600/60 pb-1">
      {children}
    </h2>
  ),
  h3: ({ children }) => (
    <h3 className="text-base font-semibold text-emerald-300 mt-3 mb-1.5 first:mt-0">{children}</h3>
  ),
  p: ({ children }) => <p className="text-sm text-slate-200 leading-relaxed mb-2 last:mb-0">{children}</p>,
  ul: ({ children }) => <ul className="list-disc pl-5 space-y-1 mb-3 text-sm text-slate-200">{children}</ul>,
  ol: ({ children }) => <ol className="list-decimal pl-5 space-y-1 mb-3 text-sm text-slate-200">{children}</ol>,
  li: ({ children }) => <li className="leading-relaxed">{children}</li>,
  strong: ({ children }) => <strong className="font-semibold text-white">{children}</strong>,
  em: ({ children }) => <em className="italic text-slate-300">{children}</em>,
  a: ({ href, children }) => (
    <a href={href} className="text-emerald-400 hover:underline" target="_blank" rel="noreferrer">
      {children}
    </a>
  ),
  code: ({ inline, children }) =>
    inline ? (
      <code className="px-1.5 py-0.5 rounded bg-slate-900 text-emerald-300 text-[0.8rem] font-mono">
        {children}
      </code>
    ) : (
      <code className="block text-[0.8rem] font-mono text-slate-200 whitespace-pre-wrap">{children}</code>
    ),
  pre: ({ children }) => (
    <pre className="bg-slate-950 border border-slate-700 rounded-xl p-3 overflow-x-auto mb-3 text-sm">
      {children}
    </pre>
  ),
  blockquote: ({ children }) => (
    <blockquote className="border-l-4 border-emerald-500/60 pl-3 my-3 text-slate-300 italic">{children}</blockquote>
  ),
  table: ({ children }) => (
    <div className="my-3 overflow-x-auto rounded-xl border border-slate-600">
      <table className="min-w-full text-sm border-collapse">{children}</table>
    </div>
  ),
  thead: ({ children }) => <thead className="bg-slate-900/90">{children}</thead>,
  tbody: ({ children }) => <tbody className="divide-y divide-slate-700">{children}</tbody>,
  tr: ({ children }) => <tr className="border-b border-slate-700 last:border-0">{children}</tr>,
  th: ({ children }) => (
    <th className="px-3 py-2 text-left text-xs font-semibold uppercase tracking-wide text-emerald-300 whitespace-nowrap">
      {children}
    </th>
  ),
  td: ({ children }) => (
    <td className="px-3 py-2 text-slate-200 align-top whitespace-pre-wrap">{children}</td>
  ),
  hr: () => <hr className="my-4 border-slate-600" />,
};

const STATUS_LABELS = {
  intent_router: 'Understanding the question…',
  retriever: 'Searching documents…',
  context_grader: 'Checking the context…',
  answer_generator: 'Writing the answer…',
  critic: 'Verifying the answer…',
  query_rewriter: 'Refining the search…',
  re_retriever: 'Searching again…',
  regenerator: 'Rewriting the answer…',
  final_decision: 'Finishing…',
  agent: 'Thinking…',
  'tool:search_documents': 'Searching your documents…',
  'tool:list_files': 'Listing your files…',
  'tool:read_document': 'Reading the document…',
  'tool:look_at_image': 'Looking at the image…',
  'tool:web_search': 'Searching the web…',
  web_fallback: 'Searching the web…',
  retry: 'Improving the answer…',
  finalize: 'Finishing…',
};

export default function MessageList({ messages, isTyping, status }) {
  const bottomRef = useRef(null);

  const lastContent = messages.at(-1)?.content;

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length, lastContent, isTyping]);

  return (
    <div className="flex-1 overflow-y-auto px-4 py-6">
      {/* Same centred column width as the input box; the scrollbar stays at the window edge. */}
      <div className="max-w-4xl mx-auto space-y-6">
        {messages.length === 0 && !isTyping && (
          <div className="text-center text-slate-500 mt-20">
            <h2 className="text-xl font-medium text-slate-300 mb-2">Self-Healing RAG Assistant</h2>
            <p className="text-sm">Upload documents and ask questions. Answers are grounded in your data.</p>
          </div>
        )}

        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            <div
              className={`max-w-[90%] md:max-w-[75%] rounded-2xl px-4 py-3 ${
                msg.role === 'user'
                  ? 'bg-emerald-600 text-white'
                  : 'bg-slate-800 text-slate-100 border border-slate-700'
              }`}
            >
              {msg.role === 'assistant' ? (
                <div className="markdown-body">
                  <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
                    {msg.content}
                  </ReactMarkdown>
                </div>
              ) : (
                <>
                  {msg.attachments?.length > 0 && (
                    <div className="flex flex-wrap justify-end gap-2 mb-2">
                      {msg.attachments.map((doc) => doc.imageUrl ? (
                          <a key={doc.id} href={doc.imageUrl} target="_blank" rel="noreferrer">
                            <img src={doc.imageUrl} alt={doc.file_name} className="max-h-48 rounded-lg" />
                          </a>
                        ) : (
                        <span
                          key={doc.id}
                          className="flex items-center gap-1 text-xs bg-emerald-700 px-2.5 py-1 rounded-lg"
                        >
                          <PaperClipIcon className="w-3.5 h-3.5 shrink-0" />
                          <span className="break-all">{doc.file_name}</span>
                        </span>
                      ))}
                    </div>
                  )}
                  <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                </>
              )}

              {msg.role === 'assistant' && (msg.sources?.length > 0 || msg.confidence != null) && (
                <SourcesPanel sources={msg.sources || []} confidence={msg.confidence} />
              )}
            </div>
          </div>
        ))}

        {isTyping && (
          <div className="flex justify-start">
            <div className="bg-slate-800 border border-slate-700 rounded-2xl px-4 py-3">
              <div className="flex gap-1.5">
                <span className="w-2 h-2 bg-slate-400 rounded-full animate-bounce" />
                <span className="w-2 h-2 bg-slate-400 rounded-full animate-bounce [animation-delay:0.15s]" />
                <span className="w-2 h-2 bg-slate-400 rounded-full animate-bounce [animation-delay:0.3s]" />
              </div>
            </div>
          </div>
        )}

        {STATUS_LABELS[status] && <p className="text-xs text-slate-500">{STATUS_LABELS[status]}</p>}

        <div ref={bottomRef} />
      </div>
    </div>
  );
}
