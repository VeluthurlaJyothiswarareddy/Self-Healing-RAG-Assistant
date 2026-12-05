import { beforeEach, describe, expect, it, vi } from 'vitest';

// A fake streaming response that delivers the body in the given pieces.
function streamResponse(pieces) {
  const encoder = new TextEncoder();
  const body = new ReadableStream({
    start(controller) {
      pieces.forEach((piece) => controller.enqueue(encoder.encode(piece)));
      controller.close();
    },
  });
  return new Response(body, { status: 200 });
}

async function loadApi(baseUrl = 'http://api.test') {
  vi.stubEnv('VITE_API_URL', baseUrl);
  vi.resetModules();
  return import('./api');
}

describe('streamMessage', () => {
  let fetchMock;
  beforeEach(() => {
    fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);
  });

  it('does not produce a double slash when the base URL ends in one', async () => {
    fetchMock.mockResolvedValue(streamResponse(['event: done\ndata: {}\n\n']));
    const { streamMessage } = await loadApi('http://api.test/');
    await streamMessage('c1', {}, () => {});
    expect(fetchMock.mock.calls[0][0]).toBe('http://api.test/chat/c1/message/stream');
  });

  it('reassembles events that are split across network packets', async () => {
    fetchMock.mockResolvedValue(
      streamResponse(['event: tok', 'en\ndata: {"text":"Hi"}\n', '\nevent: done\ndata: {"answer":"Hi"}\n\n']),
    );
    const { streamMessage } = await loadApi();
    const events = [];
    await streamMessage('c1', {}, (name, data) => events.push([name, data]));
    expect(events).toEqual([['token', { text: 'Hi' }], ['done', { answer: 'Hi' }]]);
  });

  it('throws the message from an error event', async () => {
    fetchMock.mockResolvedValue(streamResponse(['event: error\ndata: {"detail":"AI service timeout"}\n\n']));
    const { streamMessage } = await loadApi();
    await expect(streamMessage('c1', {}, () => {})).rejects.toThrow('AI service timeout');
  });

  it('throws if the connection closes before the answer finishes', async () => {
    fetchMock.mockResolvedValue(streamResponse(['event: token\ndata: {"text":"Hi"}\n\n']));
    const { streamMessage } = await loadApi();
    await expect(streamMessage('c1', {}, () => {})).rejects.toThrow('connection closed');
  });

  it('throws the server detail for a failed request', async () => {
    fetchMock.mockResolvedValue(new Response('{"detail":"Chat not found"}', { status: 404 }));
    const { streamMessage } = await loadApi();
    await expect(streamMessage('c1', {}, () => {})).rejects.toThrow('Chat not found');
  });
});
