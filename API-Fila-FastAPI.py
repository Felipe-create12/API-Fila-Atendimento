from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, validator
from typing import List, Optional
from datetime import datetime

app = FastAPI(title="API de Fila - Totem")

class Cliente(BaseModel):
    nome: str = Field(..., max_length=20)
    tipo: str = Field(..., min_length=1, max_length=1)

    @validator('tipo')
    def tipo_valido(cls, v):
        if v not in ('N', 'P'):
            raise ValueError("tipo must be 'N' or 'P'")
        return v

class ClienteArmazenado(BaseModel):
    posicao: int
    nome: str
    data_chegada: str
    tipo: str
    atendido: bool = False

# Armazenamento em memória (lista ordenada pela posicao)
fila: List[ClienteArmazenado] = []


def _reindexar():
    """Ajusta as posições para que comecem em 1 e sejam contínuas.
    Clientes com atendido=True terão posicao 0 (apenas quando movidos por PUT).
    """
    nova_pos = 1
    nova_fila = []
    for c in fila:
        if not c.atendido:
            c.posicao = nova_pos
            nova_pos += 1
            nova_fila.append(c)
    # mantemos apenas não atendidos na fila principal
    fila.clear()
    fila.extend(nova_fila)


@app.get("/fila", response_model=List[ClienteArmazenado])
def listar_fila():
    """Retorna a lista de clientes não atendidos com posicao, nome e data_chegada.
    Se a fila estiver vazia, retorna JSON vazio [] com status 200 (FastAPI já faz isso).
    """
    # Retorna somente os campos exigidos (posicao, nome, data_chegada, tipo)
    return [c for c in fila if not c.atendido]


@app.get("/fila/{id}", response_model=ClienteArmazenado)
def get_cliente(id: int):
    for c in fila:
        if c.posicao == id and not c.atendido:
            return c
    raise HTTPException(status_code=404, detail={"message": "Cliente não encontrado na posição especificada."})


@app.post("/fila", status_code=201, response_model=ClienteArmazenado)
def adicionar_cliente(c: Cliente):
    """Adiciona cliente na fila. Implementa prioridade: clientes 'P' ficam antes dos 'N'."""
    # cria objeto armazenado
    chegada = datetime.utcnow().isoformat() + 'Z'
    novo = ClienteArmazenado(posicao=0, nome=c.nome, data_chegada=chegada, tipo=c.tipo, atendido=False)

    if c.tipo == 'P':
        # inserir depois do último prioritário existente (manter ordem FIFO entre prioritários)
        idx = 0
        for i, cliente in enumerate(fila):
            if cliente.tipo == 'P':
                idx = i + 1
        fila.insert(idx, novo)
    else:
        # normal: inserir no final
        fila.append(novo)

    _reindexar()
    # retornar o cliente com posicao atualizada
    # buscar objeto (tem que ser a mesma referência)
    for cliente in fila:
        if cliente.nome == novo.nome and cliente.data_chegada == novo.data_chegada:
            return cliente
    # fallback (não deveria acontecer)
    raise HTTPException(status_code=500, detail={"message": "Erro ao adicionar cliente."})


@app.put("/fila")
def avancar_fila():
    """Atualiza posições: decrementa posicao de cada pessoa. Se estiver na posicao 1 -> posicao 0 e atendido=True."""
    if not fila:
        return {"message": "Fila vazia."}

    # Primeiro, se existe alguém na posição 1, marcar atendido e removê-lo da lista final
    atendidos = []
    if fila[0].posicao == 1:
        fila[0].atendido = True
        atendidos.append(fila[0])
        # removemos do começo
        fila.pop(0)

    # Agora reindexar para diminuir posições (reindexa atribuindo 1..n)
    _reindexar()

    return {"message": "Fila atualizada.", "atendidos": [a.nome for a in atendidos]}


@app.delete("/fila/{id}")
def deletar_cliente(id: int):
    for i, c in enumerate(fila):
        if c.posicao == id:
            fila.pop(i)
            _reindexar()
            return {"message": "Cliente removido com sucesso."}
    raise HTTPException(status_code=404, detail={"message": "Cliente não encontrado na posição especificada."})


# Rota auxiliar para limpar a fila (útil para testes) - NÃO mencionada no enunciado, mas prática para desenvolvimento
@app.post("/teste/limpar")
def limpar_fila():
    fila.clear()
    return {"message": "Fila limpa."}


# Exemplo de endpoint para visualizar estado completo (para debug)
@app.get("/debug/fila_completa")
def debug_fila():
    return fila
