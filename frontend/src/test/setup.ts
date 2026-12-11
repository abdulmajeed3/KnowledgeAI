import '@testing-library/jest-dom';
import { afterAll, afterEach, beforeAll } from 'vitest';
import { server } from './mocks/server';

beforeAll(() => {
  server.listen({ onUnhandledRequest: 'warn' });
  // Must wrap MSW's patched fetch, so it runs first and MSW never sees the signal.
  installFetchAbortShim();
});
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

// jsdom does not implement scrollIntoView; the chat page calls it on new messages.
Element.prototype.scrollIntoView = function scrollIntoView() {};

// Under jsdom, AbortController is jsdom's, but fetch is Node's, and Node's fetch rejects
// a foreign AbortSignal ("Expected signal to be an instance of AbortSignal"). Browsers
// don't have this split. Emulate browser behaviour: honour the signal ourselves and make
// an abort error the response body, as a browser does when a streaming fetch is aborted.
function installFetchAbortShim(): void {
  const nodeFetch = globalThis.fetch.bind(globalThis);
  globalThis.fetch = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const signal = init?.signal;
    if (!signal) return nodeFetch(input, init);
    const abortError = () => new DOMException('The operation was aborted.', 'AbortError');
    if (signal.aborted) throw abortError();

    const res = await nodeFetch(input, { ...init, signal: undefined });
    if (!res.body) return res;

    const upstream = res.body.getReader();
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        signal.addEventListener(
          'abort',
          () => {
            controller.error(abortError());
            void upstream.cancel().catch(() => {});
          },
          { once: true },
        );
      },
      async pull(controller) {
        try {
          const { value, done } = await upstream.read();
          if (done) controller.close();
          else controller.enqueue(value);
        } catch {
          // Already errored by an abort.
        }
      },
      cancel(reason) {
        return upstream.cancel(reason);
      },
    });
    return new Response(body, { status: res.status, statusText: res.statusText, headers: res.headers });
  };
}
