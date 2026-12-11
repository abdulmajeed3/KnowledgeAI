import { describe, expect, it } from 'vitest';
import { parseSseBuffer } from '@/services/api';

describe('parseSseBuffer', () => {
  it('parses complete events and keeps the incomplete remainder', () => {
    const { events, rest } = parseSseBuffer(
      'event: token\ndata: {"content":"Hel"}\n\nevent: token\ndata: {"conte',
    );
    expect(events).toEqual([{ event: 'token', data: '{"content":"Hel"}' }]);
    expect(rest).toBe('event: token\ndata: {"conte');
  });

  it('handles CRLF line endings and multi-line data', () => {
    const { events } = parseSseBuffer('event: x\r\ndata: a\r\ndata: b\r\n\r\n');
    expect(events).toEqual([{ event: 'x', data: 'a\nb' }]);
  });

  it('defaults the event name to "message" and skips events without data', () => {
    const { events } = parseSseBuffer(': comment\n\ndata: 1\n\n');
    expect(events).toEqual([{ event: 'message', data: '1' }]);
  });
});
