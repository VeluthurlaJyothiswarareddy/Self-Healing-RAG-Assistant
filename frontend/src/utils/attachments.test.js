import { describe, expect, it } from 'vitest';
import { groupAttachments } from './attachments';

const at = (minute) => `2026-01-01T10:0${minute}:00`;
const message = (id, role, minute) => ({ id, role, created_at: at(minute) });
const doc = (id, minute) => ({ id, upload_time: at(minute) });
const ids = (list) => list?.map((d) => d.id);

describe('groupAttachments', () => {
  const messages = [message('q1', 'user', 2), message('a1', 'assistant', 3), message('q2', 'user', 6)];

  it('puts a document on the first question sent after it was uploaded', () => {
    const result = groupAttachments(messages, [doc('d1', 1), doc('d2', 4)]);
    expect(ids(result.messages[0].attachments)).toEqual(['d1']);
    expect(result.messages[1].attachments).toBeUndefined();
    expect(ids(result.messages[2].attachments)).toEqual(['d2']);
    expect(result.pending).toEqual([]);
  });

  it('keeps a document pending until a question is sent', () => {
    expect(ids(groupAttachments(messages, [doc('late', 8)]).pending)).toEqual(['late']);
  });

  it('orders documents by upload time without changing the input', () => {
    const documents = [doc('second', 5), doc('first', 4)];
    const result = groupAttachments(messages, documents);
    expect(ids(result.messages[2].attachments)).toEqual(['first', 'second']);
    expect(ids(documents)).toEqual(['second', 'first']);
  });

  it('treats every document as pending in an empty chat', () => {
    expect(ids(groupAttachments([], [doc('d1', 1)]).pending)).toEqual(['d1']);
  });
});
