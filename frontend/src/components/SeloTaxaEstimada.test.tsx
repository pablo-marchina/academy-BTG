import { render, screen } from '@testing-library/react';
import SeloTaxaEstimada from './SeloTaxaEstimada';

test('distingue taxa observada de taxa estimada', () => {
  const { rerender } = render(<SeloTaxaEstimada taxaEstimada={false} />);
  expect(screen.getByText(/prospecto/i)).toBeInTheDocument();
  expect(screen.queryByText(/taxa estimada/i)).not.toBeInTheDocument();

  rerender(<SeloTaxaEstimada taxaEstimada />);
  expect(screen.getByText(/taxa estimada/i)).toBeInTheDocument();
});
