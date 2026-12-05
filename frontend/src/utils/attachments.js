// A document belongs to the first question sent after it was uploaded.
// Documents with no later question are still waiting in the input box.
export function groupAttachments(messages, documents) {
  const oldestFirst = [...documents].sort(
    (a, b) => new Date(a.upload_time) - new Date(b.upload_time),
  );
  const byMessage = new Map();
  const pending = [];

  for (const doc of oldestFirst) {
    const message = messages.find(
      (m) => m.role === 'user' && new Date(m.created_at) >= new Date(doc.upload_time),
    );
    if (!message) pending.push(doc);
    else byMessage.set(message.id, [...(byMessage.get(message.id) ?? []), doc]);
  }

  return {
    messages: messages.map((m) => ({ ...m, attachments: byMessage.get(m.id) })),
    pending,
  };
}
