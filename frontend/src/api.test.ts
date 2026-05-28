import { normalizeMacroCalendar } from './api';

test('normaliza calendario macro e ignora eventos invalidos', () => {
  const result = normalizeMacroCalendar({
    total: 3,
    eventos: [
      { data: '2026-06-01', indicador: 'COPOM', tipo: 'COPOM', expectativa_focus: 10.5 },
      { data: 'sem-data', indicador: 'IPCA', tipo: 'IPCA' },
      { data: '2026-06-02', tipo: 'leilao' },
    ],
    feriados_b3: ['2026-06-04', null, 'invalido'],
  });

  expect(result.eventos).toHaveLength(1);
  expect(result.eventos[0]).toMatchObject({ data: '2026-06-01', indicador: 'COPOM', tipo: 'COPOM' });
  expect(result.feriados_b3).toEqual(['2026-06-04']);
  expect(result.invalidos).toBe(2);
});
