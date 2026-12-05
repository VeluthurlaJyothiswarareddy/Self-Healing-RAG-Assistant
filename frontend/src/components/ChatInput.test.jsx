// @vitest-environment jsdom
import '@testing-library/jest-dom/vitest';
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import ChatInput from './ChatInput';

afterEach(cleanup);

function setup(props = {}) {
  const onSend = vi.fn();
  const onUpload = vi.fn();
  const view = render(<ChatInput onSend={onSend} onUpload={onUpload} documents={[]} {...props} />);
  return { onSend, onUpload, view, box: screen.getByPlaceholderText('Ask a question...') };
}

describe('ChatInput', () => {
  it('sends the trimmed question on Enter and clears the box', async () => {
    const { onSend, box } = setup();
    await userEvent.type(box, '  hello  {Enter}');
    expect(onSend).toHaveBeenCalledWith('hello');
    expect(box).toHaveValue('');
  });

  it('adds a new line on Shift+Enter without sending', async () => {
    const { onSend, box } = setup();
    await userEvent.type(box, 'a{Shift>}{Enter}{/Shift}b');
    expect(onSend).not.toHaveBeenCalled();
    expect(box).toHaveValue('a\nb');
  });

  it('does not send an empty question', async () => {
    const { onSend, box } = setup();
    await userEvent.type(box, '   {Enter}');
    expect(onSend).not.toHaveBeenCalled();
  });

  it('is locked while busy', () => {
    const { box } = setup({ disabled: true });
    expect(box).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled();
  });

  it('passes a chosen file to onUpload', async () => {
    const { onUpload, view } = setup();
    const file = new File(['x'], 'notes.txt', { type: 'text/plain' });
    await userEvent.upload(view.container.querySelector('input[type="file"]'), file);
    expect(onUpload).toHaveBeenCalledWith(file);
  });

  it('shows images as thumbnails and other files by name', () => {
    setup({
      documents: [
        { id: '1', file_name: 'photo.png', imageUrl: 'http://api.test/img' },
        { id: '2', file_name: 'report.pdf' },
      ],
    });
    expect(screen.getByRole('img', { name: 'photo.png' })).toHaveAttribute('src', 'http://api.test/img');
    expect(screen.getByText('report.pdf')).toBeInTheDocument();
  });
});
