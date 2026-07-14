import { useEffect, useRef } from 'react';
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

export default function MessageList({ messages, isTyping }) {
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isTyping]);

  return (
    <div className="flex-1 overflow-y-auto px-4 py-6 space-y-6">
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
              <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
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

      <div ref={bottomRef} />
    </div>
  );
}
