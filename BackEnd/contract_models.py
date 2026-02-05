"""
合同系统 - 数据模型和API
支持巴西牛只交易合同的生成、签名和管理
"""

from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

# 合同模板模型
class ContractTemplate(BaseModel):
    id: str
    name: str  # 例如: "活牛购销合同"
    type: str  # "live_weight" or "dead_weight"
    template_text: str  # 合同模板文本
    required_fields: List[str]  # 必填字段列表
    created_at: float
    is_active: bool = True

# 合同创建请求
class ContractCreate(BaseModel):
    template_id: str
    proposal_id: str
    custom_terms: Optional[str] = None  # 自定义条款

# 合同签名请求
class ContractSign(BaseModel):
    contract_id: str
    signature_data: str  # 签名数据（可以是验证码确认）
    signer_role: str  # "seller" or "buyer"

# 合同完整模型
class Contract(BaseModel):
    id: str
    template_id: str
    proposal_id: str
    listing_id: str
    seller_id: str
    buyer_id: str
    
    # 合同内容
    contract_text: str
    custom_terms: Optional[str] = None
    
    # 签名状态
    seller_signed: bool = False
    seller_signed_at: Optional[float] = None
    seller_signature: Optional[str] = None
    
    buyer_signed: bool = False
    buyer_signed_at: Optional[float] = None
    buyer_signature: Optional[str] = None
    
    # 状态
    status: str  # "draft", "awaiting_signatures", "partial_signed", "fully_signed", "cancelled"
    created_at: float
    updated_at: float
    
    # 财务信息
    total_amount: float
    deposit_amount: float
    deposit_percentage: float

# 巴西牛只交易合同模板（符合巴西法律）
BRAZILIAN_CONTRACT_TEMPLATES = {
    "live_weight_standard": {
        "id": "live_weight_standard",
        "name": "Contrato de Compra e Venda de Gado Vivo (Peso Vivo)",
        "type": "live_weight",
        "template_text": """
CONTRATO DE COMPRA E VENDA DE GADO BOVINO (PESO VIVO)

Pelo presente instrumento particular de compra e venda de gado bovino, de um lado:

VENDEDOR (PRODUTOR):
Nome: {seller_name}
CPF/CNPJ: {seller_tax_id}
Endereço: {seller_address}
Telefone: {seller_phone}

E de outro lado:

COMPRADOR:
Nome: {buyer_name}
CPF/CNPJ: {buyer_tax_id}
Endereço: {buyer_address}
Telefone: {buyer_phone}

Têm entre si justo e acertado o presente contrato de compra e venda, que se regerá pelas cláusulas e condições seguintes:

CLÁUSULA PRIMEIRA - DO OBJETO
O VENDEDOR vende ao COMPRADOR os seguintes animais:
- Raça: {cattle_race}
- Quantidade: {cattle_quantity} cabeças
- Idade média: {cattle_age} meses
- Sexo: {cattle_sex}
- Categoria: {cattle_category}
- Localização: {farm_location}

CLÁUSULA SEGUNDA - DO PREÇO
O preço total da transação é de R$ {total_amount} ({total_amount_written}), calculado da seguinte forma:
- Preço por arroba (@): R$ {price_per_arroba}
- Peso estimado: {estimated_weight} kg
- Total de arrobas: {total_arrobas} @
- Rendimento de carcaça aplicado: {yield_rate}%

CLÁUSULA TERCEIRA - DO SINAL (ARRAS)
Por ocasião da assinatura deste contrato, o COMPRADOR pagará ao VENDEDOR a título de sinal (arras), o valor de R$ {deposit_amount} ({deposit_amount_written}), correspondente a {deposit_percentage}% do valor total.

CLÁUSULA QUARTA - DA PESAGEM E FORMA DE PAGAMENTO
4.1. A pesagem dos animais será realizada no momento do embarque, na propriedade do VENDEDOR.
4.2. O preço final será calculado com base no peso real obtido na pesagem, utilizando o preço por arroba estabelecido.
4.3. O saldo remanescente será pago após a pesagem e antes do transporte, mediante apresentação da Nota Fiscal e GTA.

CLÁUSULA QUINTA - DAS OBRIGAÇÕES DO VENDEDOR
5.1. Fornecer animais sadios, livres de doenças infectocontagiosas.
5.2. Fornecer Guia de Trânsito Animal (GTA) válida.
5.3. Emitir Nota Fiscal de Produtor.
5.4. Disponibilizar balança aferida para pesagem.
5.5. Auxiliar no embarque dos animais.

CLÁUSULA SEXTA - DAS OBRIGAÇÕES DO COMPRADOR
6.1. Pagar o sinal no ato da assinatura do contrato.
6.2. Providenciar transporte adequado.
6.3. Efetuar o pagamento do saldo no prazo estabelecido.
6.4. Recolher FUNRURAL, se aplicável.

CLÁUSULA SÉTIMA - DO TRANSPORTE
7.1. O transporte dos animais é de responsabilidade do COMPRADOR.
7.2. Estimativa de veículos necessários: {trucks_needed} caminhões
7.3. Capacidade por veículo: {cattle_per_truck} cabeças

CLÁUSULA OITAVA - DOS IMPOSTOS E TAXAS
8.1. O FUNRURAL (2,3% sobre a receita bruta) será pago pelo COMPRADOR.
8.2. Despesas com transporte correm por conta do COMPRADOR.

CLÁUSULA NONA - DA RESCISÃO
9.1. O não pagamento do saldo no prazo estabelecido resultará em multa de 10% sobre o valor devido.
9.2. Em caso de desistência pelo COMPRADOR, o sinal pago será retido pelo VENDEDOR.
9.3. Em caso de desistência pelo VENDEDOR, este deverá devolver o sinal em dobro.

CLÁUSULA DÉCIMA - DO FORO
Fica eleito o foro da Comarca de {comarca}, Estado de {estado}, para dirimir quaisquer questões oriundas deste contrato, com renúncia expressa a qualquer outro, por mais privilegiado que seja.

E, por estarem assim justos e contratados, assinam o presente instrumento em 2 (duas) vias de igual teor e forma.

{farm_location}, {contract_date}

________________________________
VENDEDOR
CPF/CNPJ: {seller_tax_id}

________________________________
COMPRADOR
CPF/CNPJ: {buyer_tax_id}

TESTEMUNHAS:
1. ________________________________
   Nome:
   CPF:

2. ________________________________
   Nome:
   CPF:
""",
        "required_fields": [
            "seller_name", "seller_tax_id", "seller_address", "seller_phone",
            "buyer_name", "buyer_tax_id", "buyer_address", "buyer_phone",
            "cattle_race", "cattle_quantity", "cattle_age", "cattle_sex", "cattle_category",
            "farm_location", "total_amount", "price_per_arroba", "estimated_weight",
            "total_arrobas", "yield_rate", "deposit_amount", "deposit_percentage",
            "trucks_needed", "cattle_per_truck", "comarca", "estado", "contract_date"
        ]
    },
    
    "dead_weight_standard": {
        "id": "dead_weight_standard",
        "name": "Contrato de Compra e Venda de Gado (Peso Morto/Carcaça)",
        "type": "dead_weight",
        "template_text": """
CONTRATO DE COMPRA E VENDA DE GADO BOVINO (PESO MORTO)

VENDEDOR (PRODUTOR):
Nome: {seller_name}
CPF/CNPJ: {seller_tax_id}
Endereço: {seller_address}

COMPRADOR (FRIGORÍFICO):
Nome: {buyer_name}
CPF/CNPJ: {buyer_tax_id}
Endereço: {buyer_address}

OBJETO: Compra e venda de {cattle_quantity} cabeças de gado bovino, raça {cattle_race}.

PREÇO: A ser determinado após abate e pesagem de carcaça no frigorífico.
- Preço por arroba de carcaça: R$ {price_per_arroba}
- Rendimento estimado: {yield_rate}%

SINAL: R$ {deposit_amount} ({deposit_percentage}% do valor estimado)

CONDIÇÕES ESPECIAIS:
- Pesagem realizada pelo COMPRADOR após abate
- Pagamento do saldo após conferência da carcaça
- Classificação de carcaça conforme padrão MAPA

DEMAIS CLÁUSULAS: Seguem as disposições legais aplicáveis ao comércio de gado bovino no Brasil.

{farm_location}, {contract_date}

__________________          __________________
VENDEDOR                    COMPRADOR
""",
        "required_fields": [
            "seller_name", "seller_tax_id", "seller_address",
            "buyer_name", "buyer_tax_id", "buyer_address",
            "cattle_race", "cattle_quantity", "price_per_arroba",
            "yield_rate", "deposit_amount", "deposit_percentage",
            "farm_location", "contract_date"
        ]
    },
    
    "simplified": {
        "id": "simplified",
        "name": "Contrato Simplificado de Compra e Venda",
        "type": "simplified",
        "template_text": """
CONTRATO SIMPLIFICADO DE COMPRA E VENDA DE GADO

VENDEDOR: {seller_name} - CPF/CNPJ: {seller_tax_id}
COMPRADOR: {buyer_name} - CPF/CNPJ: {buyer_tax_id}

OBJETO: {cattle_quantity} cabeças de {cattle_race}
LOCAL: {farm_location}

PREÇO:
- Valor total: R$ {total_amount}
- Sinal: R$ {deposit_amount}
- Saldo: R$ {balance_amount}

FORMA DE PAGAMENTO:
- Sinal na assinatura
- Saldo após pesagem e antes do embarque

OBSERVAÇÕES: {custom_terms}

Data: {contract_date}

__________________          __________________
VENDEDOR                    COMPRADOR
""",
        "required_fields": [
            "seller_name", "seller_tax_id",
            "buyer_name", "buyer_tax_id",
            "cattle_quantity", "cattle_race",
            "farm_location", "total_amount",
            "deposit_amount", "balance_amount",
            "contract_date"
        ]
    }
}
