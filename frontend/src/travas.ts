import type { TravaCurta } from './tipos.ts'

/** Nome curto de cada trava, para as marcas e o gráfico. Trava fora daqui usa a frase da API. */
const NOMES: Record<string, string> = {
  risco_alto: 'Valor em risco acima do limite',
  reembolso_acima_do_limite: 'Reembolso acima do limite',
  acima_do_limite: 'Reenvio ou refação acima do limite',
  teto_do_dia: 'Teto do dia',
  confianca_baixa: 'IA com confiança baixa',
  resposta_reprovada: 'Resposta reprovada',
  texto_reprovado: 'Texto reprovado',
  mencao_juridica: 'Procon ou advogado',
  cliente_com_varias_excecoes: 'Cliente com várias exceções',
  em_analise: 'Já em análise',
  lote_bloqueado: 'Lote bloqueado',
  so_atraso: 'Só atraso',
  custa_mais: 'Custa mais do que recupera',
  segundo_reenvio: 'Segundo reenvio',
  atraso_longo_sem_valor: 'Atraso longo sem valor',
  regras_indisponiveis: 'Regras indisponíveis',
  ja_enviado: 'Já enviado antes',
}

export const nomeDaTrava = ({ codigo, rotulo }: TravaCurta) => NOMES[codigo] ?? rotulo.replace(/\.$/, '')
