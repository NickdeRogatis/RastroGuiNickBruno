import fs from 'node:fs/promises';
import path from 'node:path';
import assert from 'node:assert/strict';
import { Workbook, SpreadsheetFile } from '@oai/artifact-tool';

const [entrada, destino, modo] = process.argv.slice(2);
const a = JSON.parse(await fs.readFile(entrada, 'utf8'));
const wb = Workbook.create();
const nomes = ['Perfis','Comparacao','Casos','Evidencias','Lacunas','Metodo'];
const sheets = Object.fromEntries(nomes.map(n => [n, wb.worksheets.add(n)]));
const navy = '#24384B', light = '#EAF0F4', gray = '#566473';
const cases = a.perfis.flatMap(p => a.casos.filter(c => c.fundo_id === p.fundo_id));
assert.equal(cases.length,50);
for (const p of a.perfis) assert.equal(cases.filter(c => c.fundo_id === p.fundo_id).length,10);
const letter = n => { let s=''; for(n++;n>0;n=Math.floor((n-1)/26)) s=String.fromCharCode(65+(n-1)%26)+s; return s; };
const literal = v => typeof v === 'string' && /^[=+@]/.test(v) ? "'"+v : v;
const quoted = v => '"'+String(v).replaceAll('"','""')+'"';
function base(sheet, lastCol, lastRow) {
  sheet.showGridLines=false;
  const r=sheet.getRange(`A1:${lastCol}${lastRow}`);
  r.format.font={name:'Arial',size:10,color:navy};
  r.format.rowHeight=23;
  r.format.verticalAlignment='center';
}
function title(sheet,text,note,lastCol='F') {
  sheet.getRange('A2').values=[[text]];
  sheet.getRange('A2').format.font={name:'Arial',size:14,bold:true,color:navy};
  sheet.getRange(`A2:${lastCol}2`).format.borders={bottom:{style:'thin',color:'#A6B3BC'}};
  sheet.getRange('A3').values=[[note]];
  sheet.getRange('A3').format.font={name:'Arial',size:10,italic:true,color:gray};
}
function head(sheet, range) {
  sheet.getRange(range).format={fill:navy,font:{name:'Arial',size:10,bold:true,color:'#FFFFFF'},wrapText:true,
    horizontalAlignment:'center',verticalAlignment:'center',rowHeight:43};
}
function table(sheet, cols, data, name, label, note) {
  const end=letter(cols.length-1),last=data.length+5;
  base(sheet,end,last);
  title(sheet,label,note,end);
  sheet.getRange(`A5:${end}5`).values=[cols.map(c=>c[1])];
  if(data.length) sheet.getRange(`A6:${end}${last}`).values=data.map(d=>cols.map(([key,, ,type])=>{
    const value=d[key] ?? null;
    return type==='date' && value ? new Date(value+'T00:00:00Z') : literal(value);
  }));
  sheet.tables.add(`A5:${end}${last}`,true,name).style='TableStyleLight9';
  head(sheet,`A5:${end}5`);
  cols.forEach(([key,label,width,type],i)=>{
    const col=letter(i),r=sheet.getRange(`${col}6:${col}${Math.max(6,last)}`);
    sheet.getRange(`${col}1:${col}${Math.max(6,last)}`).format.columnWidth=width;
    r.format.wrapText=true;
    r.format.verticalAlignment='top';
    if(type==='number') {r.setNumberFormat('#,##0');r.format.horizontalAlignment='right';}
    if(type==='money') {r.setNumberFormat('"R$" #,##0.00');r.format.horizontalAlignment='right';}
    if(type==='date') r.setNumberFormat('dd/mm/yyyy');
  });
  sheet.freezePanes.freezeRows(5);
  sheet.freezePanes.freezeColumns(2);
  return last;
}

const caseCols=[
 ['id','Caso',24],['fundo','Fundo',31],['cnj','Processo CNJ',28],['tribunal','Tribunal de origem CNJ',17],
 ['familia','Família processual',27],['classe','Classe recebida',35],['ano_cnj','Ano do CNJ',13,'number'],
 ['posicao_recebida','Posição recebida do fundo',25],['polos_publicacoes','Polos nas publicações (A/P)',24],
 ['identidade','Vínculo externo',19],['valor_causa','Valor da causa (R$)',22,'money'],['valor_fonte','Origem do valor',23],
 ['primeira_mencao','Primeira disponibilização nominal DJEN no cache',24,'date'],['publicacoes','Comunicações DJEN',17,'number'],
 ['documentos_externos','Evidências externas',17,'number'],['cessao_vinculada','Relato nominal de cessão',26],
 ['data_cessao_candidata','Data de cessão candidata',21,'date'],['status_data_cessao','Conferência da data',32],
 ['data_compra_confirmada','Data de compra confirmada',22,'date'],['instrumento_citado','Instrumentos citados',38],
 ['banco_citado','Bancos citados (não prova cedente)',35],['garantia_mencao','Menção a garantia',26],
 ['penhora_sinal','Sinal de penhora',26],['pesquisa_negativa','Pesquisa negativa: sinal',26],
 ['acordo_sinal','Homologação: sinal',26],['pagamento_sinal','Pagamento integral: sinal',26],
 ['descumprimento_sinal','Descumprimento: sinal',26],['sinais_antes_proxy','Sinais disponíveis antes da primeira menção',48],
 ['classificacao_recebida','Classificação recebida',38],['conferencia','Conferência assistida do piloto',30],
 ['nota_conferencia','Nota da conferência anterior',75],['detalhe','Cobertura de detalhe',46],
 ['outros_cnj','Outros CNJs citados — relação a conferir',60],['fontes_sinais','Fontes dos sinais',27],['consulta','Link de consulta',45],
];
table(sheets.Casos,caseCols,cases,'CasosPiloto','Base dos 50 casos','Dados observados. Sinais são leituras automáticas; a ausência de menção não comprova ausência do fato.');
sheets.Casos.getRange('A6:AI55').format.rowHeight=82;
const colOf=key=>letter(caseCols.findIndex(c=>c[0]===key));
const range=key=>`'Casos'!$${colOf(key)}$6:$${colOf(key)}$55`;
const cnt=(f,key,crit)=>`COUNTIFS(${range('fundo')},${quoted(f)},${range(key)},${quoted(crit)})`;

const evCols=[
 ['id','Evidência',13],['caso','Caso',24],['campo_nome','Campo analisado',40],['valor','Valor / sinal',33],
 ['qualificacao','Como interpretar',57],['data_publicacao','Disponibilização / referência',18,'date'],['data_ato','Ato explícito',15,'date'],
 ['momento','Relação com primeira disponibilização nominal',31],['fonte','Fonte',23],['documento','Documento / origem',33],
 ['url','Abrir documento',25],['trecho','Trecho de suporte',110],['versao','Versão da evidência',27],['bruto_sha256','Hash da resposta original',68]
];
const fieldNames={...a.sinais,cadastro_recebido:'Metadados da planilha recebida',cessao_mencao:'Menção a cessão',
  primeira_mencao:'Primeira menção nominal/documental DJEN',
  data_cessao_candidata:'Data candidata da cessão no processo',instrumento_citado:'Instrumento citado',banco_citado:'Banco citado',valor_causa:'Valor da causa'};
table(sheets.Evidencias,evCols,a.evidencias.map(e=>({...e,campo_nome:fieldNames[e.campo] ?? e.campo})),
  'TrechosSuporte','Evidências da análise','Localize o ID do caso. Bancos, instrumentos e garantias citados exigem leitura do contexto.');
sheets.Evidencias.getRange(`A6:N${a.evidencias.length+5}`).format.rowHeight=105;
const evLinkCol=letter(evCols.findIndex(c=>c[0]==='url'));
for(let i=0;i<a.evidencias.length;i++) {
  const url=a.evidencias[i].url;
  // Excel limits the URL argument of HYPERLINK; retain longer addresses as full text.
  if(typeof url==='string' && url.startsWith('https://') && url.length<=255)
    sheets.Evidencias.getRange(`${evLinkCol}${i+6}`).formulas=[['=HYPERLINK('+quoted(url)+',"Abrir fonte")']];
}
table(sheets.Lacunas,[['caso','Caso',24],['fundo','Fundo',31],['cnj','Processo CNJ',28],
 ['pendencias','Informações que faltam',85],['conferencia','Leitura assistida anterior',28],['nota','Observação da conferência',85],
 ['proxima_verificacao','Próxima verificação',65]],a.lacunas,'LacunasCasos','Pendências para estudar aquisições',
 'Priorize instrumento de cessão, identidade das partes e cronologia. A conferência anterior abrange trechos selecionados.');
sheets.Lacunas.getRange('A6:G55').format.rowHeight=105;

const comp=sheets.Comparacao;
base(comp,'F',65);
title(comp,'Comparação dos cinco fundos','Cada coluna contém 10 casos selecionados. Contagens descrevem o piloto; não estimam a carteira.');
comp.getRange('A1:A65').format.columnWidth=54;
comp.getRange('B1:F65').format.columnWidth=24;
comp.getRange('A5:F5').values=[['Indicador','Miruna','Strategi','SC1','Alternative I','Invista CF']];
head(comp,'A5:F5');
const metrics=[
 ['n','Casos na seleção','n'],
 ['nominais','Vínculos nominais / documentais','nominais'],
 ['material','Casos com material externo','count','documentos_externos','>0'],
 ['primeira','Primeira disponibilização nominal localizada (n)','count','primeira_mencao','>0'],
 ['detalhe','Capa e movimentos parciais (n)','count','detalhe','Capa/movimentos parciais'],
 ['publicacoes','Comunicações DJEN (não são processos)','sum','publicacoes'],
 ['sep1','Perfil processual','section'],
 ['exec','Execução / cumprimento','count','familia','Execução / cumprimento'],
 ['recursos','Recurso','count','familia','Recurso'],
 ['embargos','Embargos','count','familia','Embargos'],
 ['fiscal','Execução fiscal','count','familia','Execução fiscal'],
 ['incidente','Incidente','count','familia','Incidente'],
 ['outros','Conhecimento / outros','count','familia','Conhecimento / outros'],
 ['seporigem','Tribunais — todas as origens observadas','section'],
 ...[...new Set(cases.map(c=>c.tribunal))].sort().map(t=>['tribunal_'+t.toLowerCase(),t+' (origem do CNJ)','count','tribunal',t]),
 ['sep2','Valores disponíveis — não são preço de compra','section'],
 ['nvalores','Valores da causa disponíveis (n)','numberCount','valor_causa'],
 ['cobvalor','Cobertura do valor da causa (%)','coverage'],
 ['mediana','Mediana dos valores disponíveis (R$)','median','valor_causa'],
 ['minimo','Menor valor disponível (R$)','min','valor_causa'],
 ['maximo','Maior valor disponível (R$)','max','valor_causa'],
 ['sep3','Menções / sinais no material externo','section'],
 ...Object.entries(a.sinais).map(([k,v])=>[k,v,'count',k,'Localizada']),
 ['datas','Data de cessão candidata (não confirmada)','count','data_cessao_candidata','>0'],
 ['compras','Data de compra confirmada (n)','count','data_compra_confirmada','>0'],
];
const rows=Object.fromEntries(metrics.map((m,i)=>[m[0],i+6]));
// A grid selected by fund name keeps monetary statistics correct when Casos is sorted.
const helperHeader=metrics.length+12,helperFirst=helperHeader+1,helperLast=helperHeader+50;
comp.getRange(`A${helperHeader-1}`).values=[['Apoio ao cálculo: valores da causa selecionados pelo nome do fundo']];
comp.getRange(`A${helperHeader}:F${helperHeader}`).values=[['Caso','Miruna','Strategi','SC1','Alternative I','Invista CF']];
head(comp,`A${helperHeader}:F${helperHeader}`);
comp.getRange(`A${helperFirst}:F${helperLast}`).formulas=cases.map((_,j)=>{
  const r=j+6;
  return [`='Casos'!A${r}`,...a.perfis.map(p=>`=IF('Casos'!B${r}=${quoted(p.fundo)},IF(ISNUMBER('Casos'!K${r}),'Casos'!K${r},""),"")`)];
});
comp.getRange(`B${helperFirst}:F${helperLast}`).setNumberFormat('"R$" #,##0.00');
for(let j=0;j<metrics.length;j++) {
  const [key,label,kind,field,criterion]=metrics[j],r=j+6;
  comp.getRange(`A${r}`).values=[[label]];
  if(kind==='section') {
    comp.getRange(`A${r}:F${r}`).format.fill=light;
    comp.getRange(`A${r}`).format.font.bold=true;
    comp.getRange(`A${r}:F${r}`).format.rowHeight=29;
    continue;
  }
  a.perfis.forEach((p,i)=>{
    const c=letter(i+1);
    const block=`${c}${helperFirst}:${c}${helperLast}`;
    let formula;
    if(kind==='n') formula=`COUNTIFS(${range('fundo')},${quoted(p.fundo)})`;
    if(kind==='nominais') formula=`${cnt(p.fundo,'identidade','nominal')}+${cnt(p.fundo,'identidade','documental')}`;
    if(kind==='count') formula=cnt(p.fundo,field,criterion);
    if(kind==='sum') formula=`SUMIFS(${range(field)},${range('fundo')},${quoted(p.fundo)})`;
    if(kind==='numberCount') formula=`COUNT(${block})`;
    if(kind==='coverage') formula=`${c}${rows.nvalores}/${c}${rows.n}`;
    if(['median','min','max'].includes(kind)) formula=`IF(COUNT(${block})=0,"",${{median:'MEDIAN',min:'MIN',max:'MAX'}[kind]}(${block}))`;
    comp.getRange(`${c}${r}`).formulas=[['='+formula]];
    comp.getRange(`${c}${r}`).setNumberFormat(kind==='coverage'?'0%':(['median','min','max'].includes(kind)?'"R$" #,##0.00':'#,##0'));
  });
}
comp.getRange(`A6:A${metrics.length+5}`).format.wrapText=true;
comp.getRange(`B6:F${metrics.length+5}`).format.horizontalAlignment='right';
comp.getRange(`B${rows.exec}:F${rows.outros}`).conditionalFormats.add('colorScale',{colors:['#FFFFFF','#D2DFE8','#738EA5']});
const foot=metrics.length+7;
comp.getRange(`A${foot}`).values=[['Zero indica nenhuma ocorrência localizada; não comprova inexistência do fato.']];
comp.getRange(`A${foot+1}`).values=[['Medianas com poucos valores descrevem somente os valores encontrados. Não foram somados valores da causa.']];
comp.getRange(`A${foot}:F${foot+1}`).format.font={name:'Arial',size:10,italic:true,color:gray};
comp.freezePanes.freezeRows(5);
comp.freezePanes.freezeColumns(1);

const perf=sheets.Perfis;
base(perf,'F',79);
title(perf,'Perfil observado dos fundos','50 casos, 10 por fundo. A seleção foi feita por sinais de acordo e diversidade; não é representativa.');
perf.tabColor=navy;
perf.getRange('A1:A79').format.columnWidth=46;
perf.getRange('B1:B79').format.columnWidth=16;
perf.getRange('C1:C79').format.columnWidth=13;
perf.getRange('D1:D79').format.columnWidth=18;
perf.getRange('E1:E79').format.columnWidth=13;
perf.getRange('F1:F79').format.columnWidth=35;
for(let i=0;i<a.perfis.length;i++) {
  const p=a.perfis[i],r=6+i*14,c=letter(i+1);
  perf.getRange(`A${r}`).values=[[p.fundo]];
  perf.getRange(`A${r}`).format.font={name:'Arial',size:12,bold:true,color:navy};
  perf.getRange(`F${r}`).values=[['CNPJ '+p.cnpj]];
  perf.getRange(`F${r}`).format.font.color=gray;
  perf.getRange(`A${r}:F${r}`).format.borders={bottom:{style:'thin',color:'#BAC6CF'}};
  perf.getRange(`A${r+1}:E${r+1}`).values=[['Característica no material','Fundo (n/10)','% de 10','Demais (n/40)','% de 40']];
  head(perf,`A${r+1}:E${r+1}`);
  const keys=['exec','recursos','cessao_vinculada','garantia_mencao','penhora_sinal'];
  keys.forEach((key,j)=>{
    const rr=r+2+j,cr=rows[key];
    const label=key==='cessao_vinculada'?'Relato nominal de cessão':metrics.find(m=>m[0]===key)[1];
    perf.getRange(`A${rr}`).values=[[label]];
    perf.getRange(`B${rr}:E${rr}`).formulas=[[
      `='Comparacao'!${c}${cr}`,`=B${rr}/'Comparacao'!${c}${rows.n}`,
      `=SUM('Comparacao'!B${cr}:F${cr})-B${rr}`,`=D${rr}/(SUM('Comparacao'!B${rows.n}:F${rows.n})-'Comparacao'!${c}${rows.n})`
    ]];
    perf.getRange(`C${rr}`).setNumberFormat('0.0%');
    perf.getRange(`E${rr}`).setNumberFormat('0.0%');
    if(j%2===0) perf.getRange(`A${rr}:E${rr}`).format.fill='#F3F6F8';
  });
  perf.getRange(`A${r+8}`).values=[['Valores da causa disponíveis (n/10)']];
  perf.getRange(`B${r+8}`).formulas=[[`='Comparacao'!${c}${rows.nvalores}`]];
  perf.getRange(`D${r+8}`).values=[['Mediana (R$)']];
  perf.getRange(`E${r+8}:F${r+8}`).formulas=[[
    `=IF('Comparacao'!${c}${rows.nvalores}=0,"",'Comparacao'!${c}${rows.mediana})`,
    `=IF('Comparacao'!${c}${rows.nvalores}=0,"Sem valores",IF('Comparacao'!${c}${rows.nvalores}<3,"Poucos valores: leitura limitada","Valores observados; não é preço"))`
  ]];
  perf.getRange(`E${r+8}`).setNumberFormat('#,##0.00');
  const cs=cases.filter(x=>x.fundo_id===p.fundo_id);
  const ordered=Object.entries(p.tribunais).sort((x,y)=>y[1]-x[1]);
  const top=ordered.filter(x=>x[1]===ordered[0][1]).map(x=>x[0]).join(', ');
  const familia=Object.entries(p.familias).sort((x,y)=>y[1]-x[1])[0];
  perf.getRange(`A${r+9}`).values=[[`Família mais frequente: ${familia[0]} (${familia[1]}/10). Verificar se o padrão se mantém em amostra independente.`]];
  perf.getRange(`A${r+10}`).values=[[`Origem mais presente: ${top} (${ordered[0][1]}/10 cada). Vínculo nominal/documental: ${p.n_nominais}/10.`]];
  perf.getRange(`A${r+11}`).values=[[`Data de cessão candidata: ${p.n_data_cessao_candidata}/10. Datas de compra confirmadas: 0/10. Não há perfil pré-compra validado.`]];
  const observacao=cs.some(x=>x.conferencia==='vinculo_pendente')?'Há vínculo de fundo pendente; conferir antes de atribuir o caso à carteira.':'Comparação com os outros 40 casos do piloto; não é mercado nem conjunto de compras recusadas.';
  perf.getRange(`A${r+12}`).values=[[observacao]];
  perf.getRange(`A${r+9}:F${r+12}`).format.font={name:'Arial',size:10,italic:true,color:gray};
}

const metodo=sheets.Metodo;
const definitions=[
 ['Objetivo','Descrever os casos dos cinco fundos e apontar hipóteses para pesquisa; não comprovar critérios de compra.'],
 ['Unidade','Um par fundo/processo. Execução, embargos e recursos podem pertencer ao mesmo crédito; não representam aquisições independentes.'],
 ['Amostra','50 casos, dez por fundo, selecionados no piloto por recência e diversidade. A origem privilegia acordos e tratativas. Não é amostra aleatória.'],
 ['Comparação','Cada fundo é comparado aos outros quarenta casos do mesmo piloto. Não existe grupo externo, lista de ofertas ou de compras recusadas.'],
 ['Cobertura','Contagens de sinais usam dez casos por fundo. A cobertura de material externo e de valor é mostrada separadamente. Ausência de informação não é evidência negativa.'],
 ['Vínculo','Nominal = nome específico do fundo em parte estruturada. Documental = documento coincidente. Pendente = atribuição ainda insuficiente. Nenhum desses estados, sozinho, prova compra.'],
 ['Cessão','Relato nominal de cessão é extração automática do contexto; pode ser histórico e não comprova titularidade atual, preço, formalização válida ou compra individual.'],
 ['Data candidata','Data ligada textualmente à formalização de uma cessão mencionada no processo. O instrumento e a ligação com o fundo precisam de conferência; não é data de compra confirmada.'],
 ['Primeira menção','Menor data de disponibilização DJEN no cache com parte nominal/documental do fundo. A aba Evidencias identifica o documento e as partes. Não é necessariamente a primeira atuação ou aquisição.'],
 ['Antes / depois','Compara datas de disponibilização DJEN (campo original data_disponibilizacao), não datas dos fatos. Para metadados recebidos, a coluna exibe a data de referência da planilha. A data explícita de ato permanece separada. Sem referência temporal, não se conclui ausência de sinal anterior.'],
 ['Valor da causa','Capa e-SAJ quando disponível; caso contrário, valor recebido na planilha. São valores observados sem atualização monetária; não são saldo, preço, recuperação ou rentabilidade. Não foram somados.'],
 ['Classe e posição','Classificação e posição recebidas preservadas. A família processual é agrupamento descritivo; polo passivo de embargos não torna o fundo devedor.'],
 ['Bancos / instrumentos','São menções, que podem pertencer a histórico, argumento ou precedente. Banco citado não é automaticamente cedente; instrumento citado não é automaticamente título adquirido.'],
 ['Garantias / sinais','Garantia é menção textual. Penhora, homologação, pesquisa negativa, pagamento e descumprimento são sinais automáticos do processo; não provam resultado do fundo.'],
 ['Conferência anterior','Notas do piloto resultam de leitura assistida de trechos selecionados. Não equivalem a auditoria integral ou revisão profissional dos autos.'],
 ['Dados ausentes','Não há extração estruturada validada de devedor, setor, cedente, lote de aquisição, preço de compra, custos e recebimentos. Esses campos não foram inferidos.'],
 ['Regulamentos','Não integrados nesta etapa. As hipóteses observadas ainda precisam ser confrontadas com políticas e documentos de aquisição.'],
 ['Atualização','Execute novamente o comando da análise. Casos e Evidencias são fotografia do cache; as fórmulas da comparação refletem as linhas dessa fotografia.'],
 ['Fontes','Metadados e seleção do piloto; evidências atuais DJEN/e-SAJ; notas da conferência assistida. Fonte, documento, versão, URL e trecho estão na aba Evidencias.'],
 ['Links longos','Endereços acima de 255 caracteres aparecem completos como texto para evitar erro de fórmula no Excel. Copie o endereço para abrir no navegador.'],
 ['Gerado em (UTC)',a.metadados.gerado_em],['Versão das regras',a.metadados.versao],
 ['SHA-256 do snapshot',a.metadados.snapshot_sha256],['SHA-256 da seleção',a.metadados.selecao_sha256],
];
base(metodo,'B',definitions.length+5);
title(metodo,'Método e limites','As proporções são descritivas do piloto. Os 50 casos não permitem afirmar preferência ou rentabilidade.','B');
metodo.getRange('A5:B5').values=[['Item','Definição']];
metodo.getRange(`A6:B${definitions.length+5}`).values=definitions;
metodo.getRange(`A1:A${definitions.length+5}`).format.columnWidth=32;
metodo.getRange(`B1:B${definitions.length+5}`).format.columnWidth=116;
metodo.getRange(`A6:B${definitions.length+5}`).format.wrapText=true;
metodo.getRange(`A6:B${definitions.length+5}`).format.verticalAlignment='top';
definitions.forEach(([k,v],i)=>metodo.getRange(`A${i+6}:B${i+6}`).format.rowHeight=Math.max(30,Math.ceil(v.length/110)*15+12));
head(metodo,'A5:B5');
metodo.freezePanes.freezeRows(5);

wb.recalculate();
// Verify from case rows, then change one input and ensure the comparison recalculates.
for(let i=0;i<a.perfis.length;i++) {
  const c=letter(i+1),p=a.perfis[i];
  assert.equal(comp.getRange(`${c}${rows.n}`).values[0][0],10);
  assert.equal(comp.getRange(`${c}${rows.material}`).values[0][0],p.n_com_material);
  assert.equal(comp.getRange(`${c}${rows.nvalores}`).values[0][0],p.n_valores);
}
const old=sheets.Casos.getRange('K6').values;
sheets.Casos.getRange('K6').values=[[null]];
wb.recalculate();
assert.equal(comp.getRange(`B${rows.nvalores}`).values[0][0],cases.slice(1,10).filter(c=>c.valor_causa!==null).length);
sheets.Casos.getRange('K6').values=old;
wb.recalculate();
await fs.mkdir(destino,{recursive:true});
await fs.writeFile(path.join(destino,'verificacao.json'),JSON.stringify({abas:nomes,linhas_casos:cases.length,
  linhas_evidencias:a.evidencias.length,metricas:rows,denominadores:a.perfis.map(p=>p.n),teste_recalculo:true},null,2));
console.log('Fórmulas e denominadores conferidos.');
if(modo==='render') {
  const previews=path.join(destino,'previews');
  await fs.mkdir(previews,{recursive:true});
  for(const [name,range] of [['Perfis','A1:F18'],['Comparacao','A1:F23'],['Casos','A1:F10'],
      ['Evidencias','A1:F9'],['Lacunas','A1:D9'],['Metodo','A1:B12']]) {
    const blob=await wb.render({sheetName:name,range,scale:1,format:'png'});
    await fs.writeFile(path.join(previews,name+'.png'),new Uint8Array(await blob.arrayBuffer()));
    console.log('Prévia: '+name);
  }
}
const result=await SpreadsheetFile.exportXlsx(wb);
const temp=path.join(destino,'.perfis_fundos_piloto_50.tmp.xlsx');
await result.save(temp);
await fs.rename(temp,path.join(destino,'perfis_fundos_piloto_50.xlsx'));
console.log('Excel salvo.');
