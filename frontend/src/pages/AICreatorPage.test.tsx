import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { AICreatorPage } from './AICreatorPage';

describe('AICreatorPage', () => {
  it('renders instruction textarea and example prompt chips', () => {
    render(
      <MemoryRouter>
        <AICreatorPage />
      </MemoryRouter>,
    );
    expect(screen.getByText('AI Workflow Creator')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Generate Workflow/i })).toBeDisabled();
    expect(screen.getByText('Example 1')).toBeInTheDocument();
  });
});
