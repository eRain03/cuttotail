"""
巴西牛只交易合同模板
符合巴西法律要求
"""

# ============================================
# 模板 1: 标准牲畜购销合同
# ============================================
STANDARD_CONTRACT = """
CONTRATO DE COMPRA E VENDA DE GADO
(Contrato de Compra e Venda de Bovinos)

PELO PRESENTE INSTRUMENTO PARTICULAR DE COMPRA E VENDA DE GADO, as partes:

VENDEDOR (FORNECEDOR):
Nome: {seller_name}
CPF/CNPJ: {seller_tax_id}
Endereço: {seller_address}
Telefone: {seller_phone}

COMPRADOR:
Nome: {buyer_name}
CPF/CNPJ: {buyer_tax_id}
Endereço: {buyer_address}
Telefone: {buyer_phone}

OBJETO DO CONTRATO:
{quantity} cabeças de gado da raça {breed}, com as seguintes características:
- Idade: {age} meses
- Sexo: {sex}
- Peso estimado: {estimated_weight} kg
- Tipo de peso: {weight_type}
- Localização: {farm_address}

VALOR E CONDIÇÕES DE PAGAMENTO:
- Preço por @ (arroba): R$ {price_per_arroba}
- Total de @: {total_arrobas}
- Valor total estimado: R$ {total_price}
- Sinal/Arras: R$ {deposit_amount} ({deposit_percentage}% do valor total)
- Rendimento de carcaça: {yield_rate}%

FORMA DE PAGAMENTO:
1. Sinal de {deposit_percentage}% no ato da assinatura
2. Saldo restante após pesagem e abate, deduzidos:
   - Taxa de transporte: R$ {transport_fee}
   - FUNRURAL (0,2%): R$ {funrural_tax}
   - Outras despesas acordadas

ENTREGA E PESAGEM:
- Data prevista de carregamento: {loading_date}
- Local de carregamento: {farm_address}
- Pesagem: {weighing_type}
- Número de caminhões necessários: {trucks_needed}
- Capacidade por caminhão: {cattle_per_truck} cabeças

DOCUMENTAÇÃO:
- GTA (Guia de Trânsito Animal): Fornecida pelo vendedor
- Nota Fiscal Eletrônica (NF-e): Emitida pelo vendedor
- Certificado sanitário: Conforme legislação vigente

CLÁUSULAS ESPECIAIS:
1. O gado será entregue em perfeitas condições sanitárias
2. Todos os animais possuem vacinação em dia conforme legislação
3. O vendedor garante a procedência legal dos animais
4. A pesagem será realizada em balança certificada pelo INMETRO
5. Qualquer divergência de peso será resolvida através da pesagem oficial

RESCISÃO:
Em caso de descumprimento, a parte inadimplente pagará multa de 10% sobre o valor total do contrato, além de perdas e danos.

FORO:
As partes elegem o foro da comarca de {state}, Brasil, para dirimir quaisquer questões oriundas deste contrato.

{city}, {contract_date}

_________________________________
{seller_name}
VENDEDOR (CPF/CNPJ: {seller_tax_id})

_________________________________
{buyer_name}
COMPRADOR (CPF/CNPJ: {buyer_tax_id})

TESTEMUNHAS:
1. _________________________
2. _________________________
"""

# ============================================
# 模板 2: 合同简化版（小型交易）
# ============================================
SIMPLIFIED_CONTRACT = """
CONTRATO SIMPLIFICADO DE COMPRA E VENDA DE GADO

VENDEDOR: {seller_name} (CPF/CNPJ: {seller_tax_id})
Endereço: {seller_address}

COMPRADOR: {buyer_name} (CPF/CNPJ: {buyer_tax_id})
Endereço: {buyer_address}

OBJETO: {quantity} cabeças de gado {breed}, {age} meses, {sex}
Localização: {farm_address}

PREÇO: R$ {price_per_arroba} por @ × {total_arrobas} @ = R$ {total_price}
Sinal: R$ {deposit_amount} ({deposit_percentage}%)
Saldo: Após pesagem e abate

PESAGEM: {weighing_type}
Rendimento: {yield_rate}%

ENTREGA: {loading_date} em {farm_address}

DOCUMENTOS: GTA e NF-e fornecidos pelo vendedor

Este contrato é regido pelas leis brasileiras.

{city}, {contract_date}

_____________________          _____________________
{seller_name}                  {buyer_name}
VENDEDOR                       COMPRADOR
"""

# ============================================
# 模板 3: 合同完整版（大型交易/屠宰场）
# ============================================
COMPLETE_CONTRACT = """
CONTRATO DE COMPRA E VENDA DE BOVINOS PARA ABATE
(Com Cláusulas de Garantia e Rendimento de Carcaça)

Entre as partes qualificadas:

═══════════════════════════════════════════════════
VENDEDOR (PRODUTOR RURAL)
═══════════════════════════════════════════════════
Nome/Razão Social: {seller_name}
CPF/CNPJ: {seller_tax_id}
IE (Inscrição Estadual): {seller_ie}
Endereço completo: {seller_address}
Telefone/Celular: {seller_phone}
E-mail: {seller_email}

═══════════════════════════════════════════════════
COMPRADOR (FRIGORÍFICO/ABATEDOURO)
═══════════════════════════════════════════════════
Nome/Razão Social: {buyer_name}
CNPJ: {buyer_tax_id}
IE (Inscrição Estadual): {buyer_ie}
Endereço completo: {buyer_address}
Telefone/Celular: {buyer_phone}
E-mail: {buyer_email}

═══════════════════════════════════════════════════
OBJETO DO CONTRATO
═══════════════════════════════════════════════════

Quantidade: {quantity} cabeças de gado bovino
Raça: {breed}
Categoria: {category}
Idade média: {age} meses
Sexo: {sex}
Peso médio estimado por cabeça: {weight_per_head} kg
Peso total estimado: {estimated_weight} kg
Total em Arrobas (@): {total_arrobas} @ (1 @ = 15 kg)

Localização dos animais:
{farm_address}
Link Google Maps: {google_maps_link}

═══════════════════════════════════════════════════
VALORES E CONDIÇÕES COMERCIAIS
═══════════════════════════════════════════════════

Preço por Arroba (@): R$ {price_per_arroba}
Valor Total Estimado: R$ {total_price}

TIPO DE TRANSAÇÃO: {weight_type_description}

{payment_conditions}

SINAL/ARRAS (Reserva):
- Percentual: {deposit_percentage}%
- Valor: R$ {deposit_amount}
- Forma de pagamento: PIX/Transferência bancária
- Prazo: No ato da assinatura do contrato

SALDO DEVEDOR:
- Será calculado com base na pesagem {weighing_description}
- Rendimento de carcaça acordado: {yield_rate}%
- Uso de peso líquido: {use_net_weight_description}

DEDUÇÕES DO VALOR FINAL:
- FUNRURAL (0,2% sobre o valor bruto): R$ {funrural_tax}
- Frete/Transporte: R$ {transport_fee}
- Outras despesas acordadas: Conforme negociação

═══════════════════════════════════════════════════
LOGÍSTICA E TRANSPORTE
═══════════════════════════════════════════════════

Data prevista de carregamento: {loading_date}
Local de carregamento: {farm_address}

Número de caminhões necessários: {trucks_needed}
Capacidade por caminhão: {cattle_per_truck} cabeças

RESPONSABILIDADES:
- Carregamento: {loading_responsibility}
- Transporte: {transport_responsibility}
- Seguro: {insurance_responsibility}

═══════════════════════════════════════════════════
PESAGEM E CLASSIFICAÇÃO
═══════════════════════════════════════════════════

TIPO DE PESO: {weight_type}

{weighing_details}

Balança: Certificada pelo INMETRO
Tolerância de variação: 3% (três por cento)
Classificação de carcaça: Conforme Portaria MAPA nº 612/1989

═══════════════════════════════════════════════════
DOCUMENTAÇÃO OBRIGATÓRIA
═══════════════════════════════════════════════════

O VENDEDOR se compromete a fornecer:

1. GTA (Guia de Trânsito Animal)
   - Emitida pela Secretaria de Agricultura do Estado
   - Válida e com todos os carimbos necessários

2. Nota Fiscal Eletrônica (NF-e)
   - Série e número: A ser emitida
   - CFOP adequado à operação

3. Certificado Sanitário
   - Comprovante de vacinação obrigatória
   - Atestado de sanidade animal

4. Comprovante de Origem
   - Certidão negativa de embargo ambiental
   - Declaração de não localização em área indígena

═══════════════════════════════════════════════════
GARANTIAS E OBRIGAÇÕES DO VENDEDOR
═══════════════════════════════════════════════════

1. Garante que os animais são de sua propriedade legítima
2. Garante que os animais estão livres de ônus ou gravames
3. Garante a sanidade dos animais conforme legislação vigente
4. Garante que os animais possuem vacinação em dia:
   - Febre Aftosa
   - Brucelose
   - Raiva
   - Outras conforme legislação estadual

5. Responsabiliza-se por qualquer vício oculto nos primeiros 30 dias

═══════════════════════════════════════════════════
GARANTIAS E OBRIGAÇÕES DO COMPRADOR
═══════════════════════════════════════════════════

1. Realizar o pagamento conforme condições acordadas
2. Realizar a pesagem em balança certificada
3. Fornecer laudo de classificação de carcaça
4. Permitir acompanhamento da pesagem por representante do vendedor
5. Devolver o sinal/arras em caso de rendimento inferior ao acordado

═══════════════════════════════════════════════════
CONDIÇÕES ESPECIAIS
═══════════════════════════════════════════════════

{special_conditions}

═══════════════════════════════════════════════════
PRAZO E RESCISÃO
═══════════════════════════════════════════════════

PRAZO: Este contrato tem prazo determinado até {contract_expiry_date}

RESCISÃO:
- Por acordo mútuo: Sem penalidades
- Por inadimplência: Multa de 10% + perdas e danos
- Caso fortuito/Força maior: Sem penalidades, com devolução de valores pagos

MULTA POR DESCUMPRIMENTO: 10% sobre o valor total do contrato

═══════════════════════════════════════════════════
DISPOSIÇÕES GERAIS
═══════════════════════════════════════════════════

1. Este contrato obedece à legislação brasileira vigente:
   - Código Civil Brasileiro (Lei 10.406/2002)
   - Regulamento de Inspeção Sanitária (RIISPOA)
   - Portarias do MAPA
   - Legislação tributária estadual e federal

2. Qualquer alteração deve ser feita por escrito e assinada por ambas as partes

3. As partes elegem o foro da comarca de {state}, {city}, Brasil

4. Este contrato foi assinado digitalmente através da plataforma Cattle Match System

═══════════════════════════════════════════════════
ASSINATURAS
═══════════════════════════════════════════════════

{city}, {state}, {contract_date}

_________________________________
{seller_name}
VENDEDOR
CPF/CNPJ: {seller_tax_id}
Assinatura Digital: {seller_signature}

_________________________________
{buyer_name}
COMPRADOR
CNPJ: {buyer_tax_id}
Assinatura Digital: {buyer_signature}

TESTEMUNHAS:
1. Nome: __________________ CPF: __________________
2. Nome: __________________ CPF: __________________

═══════════════════════════════════════════════════
CÓDIGO DE VERIFICAÇÃO DIGITAL
═══════════════════════════════════════════════════
Contrato ID: {contract_id}
Hash SHA256: {contract_hash}
Data de criação: {contract_timestamp}
Plataforma: Cattle Match System v2.0
═══════════════════════════════════════════════════
"""

# ============================================
# 辅助函数：生成描述文本
# ============================================

def get_weight_type_description(weight_type):
    if weight_type == "live":
        return "PESO VIVO (pesagem antes do carregamento)"
    else:
        return "PESO MORTO (pesagem após abate - carcaça)"

def get_weighing_description(weight_type):
    if weight_type == "live":
        return "no momento do carregamento (peso vivo)"
    else:
        return "após o abate no frigorífico (peso de carcaça)"

def get_payment_conditions(weight_type):
    if weight_type == "live":
        return """CONDIÇÃO DE PAGAMENTO (PESO VIVO):
- Pesagem no carregamento
- Pagamento em até 5 dias após pesagem final
- Base de cálculo: Peso vivo × Preço por @ × Rendimento de carcaça"""
    else:
        return """CONDIÇÃO DE PAGAMENTO (PESO MORTO):
- Pesagem após abate no frigorífico
- Pagamento em até 7 dias após abate e pesagem
- Base de cálculo: Peso de carcaça × Preço por @"""

def get_weighing_details(weight_type):
    if weight_type == "live":
        return """PESO VIVO:
- Pesagem realizada na fazenda ou em balança rodoviária certificada
- Animais em jejum de 12-16 horas
- Deságio aplicado conforme rendimento de carcaça acordado
- Acompanhamento obrigatório de ambas as partes"""
    else:
        return """PESO MORTO (CARCAÇA):
- Pesagem realizada no frigorífico após abate
- Carcaça quente (logo após abate)
- Classificação conforme padrão MAPA
- Laudo técnico de classificação obrigatório"""

def get_use_net_weight_description(use_net_weight):
    if use_net_weight:
        return "SIM - Cálculo sobre peso líquido real (sem aplicação de rendimento)"
    else:
        return "NÃO - Cálculo sobre peso com aplicação de rendimento de carcaça"
