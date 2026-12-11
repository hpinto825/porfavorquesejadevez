import os
from flask import Flask, render_template, abort, request
import db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, 'templates')

APP = Flask(__name__, template_folder=TEMPLATE_DIR)

# ==============================================================================
# 1. PÁGINA DE ENTRADA (/)
# ==============================================================================

@APP.route('/')
def index():
    stats = {
        'cursos': db.execute('SELECT COUNT(*) AS n FROM CURSO').fetchone()['n'],
        'unidades_org': db.execute('SELECT COUNT(*) AS n FROM UNIDADE_ORG').fetchone()['n'],
        'estabelecimentos': db.execute('SELECT COUNT(*) AS n FROM ESTABELECIMENTO').fetchone()['n'],
        'municipios': db.execute('SELECT COUNT(*) AS n FROM MUNICIPIO').fetchone()['n'],
        'distritos': db.execute('SELECT COUNT(*) AS n FROM DISTRITO').fetchone()['n'],
        'regioes': db.execute('SELECT COUNT(*) AS n FROM REGIAO').fetchone()['n'],
        'areas_detalhadas': db.execute('SELECT COUNT(DISTINCT CodigoAreaDetalhada) AS n FROM CURSO').fetchone()['n'],
        'areas_especificas': db.execute('SELECT COUNT(DISTINCT CodigoAreaEspecifica) AS n FROM AREA_DETALHADA').fetchone()['n'],
        'areas_formacao': db.execute('''
            SELECT COUNT(DISTINCT AE.CodigoArea) AS n
            FROM AREA_ESPECIFICA AE
            JOIN AREA_DETALHADA AD ON AE.CodigoAreaEspecifica = AD.CodigoAreaEspecifica
        ''').fetchone()['n'],
    }
    return render_template('index.html', stats=stats)


# --- PESQUISA GLOBAL (CURSOS E ÁREAS) ---
@APP.route('/pesquisa')
def pesquisa():
    q = request.args.get('q', '').strip()
    tipo = request.args.get('tipo', 'todos')
    if tipo not in ('todos', 'cursos', 'areas'):
        tipo = 'todos'

    resultados_cursos = []
    resultados_areas_formacao = []
    resultados_areas_especificas = []
    resultados_areas_detalhadas = []

    if q:
        termo = f'%{q}%'
        if tipo in ('todos', 'cursos'):
            resultados_cursos = db.execute('''
                SELECT C.CodigoCurso, C.Curso, C.Ciclo, C.Ano, C.Total,
                       U.CodigoUO, U.UnidadeOrg,
                       AD.CodigoAreaDetalhada, AD.AreaDetalhada
                FROM CURSO C
                LEFT JOIN UNIDADE_ORG U ON C.CodigoUO = U.CodigoUO
                LEFT JOIN AREA_DETALHADA AD ON C.CodigoAreaDetalhada = AD.CodigoAreaDetalhada
                WHERE C.Curso LIKE ? OR C.CodigoCurso LIKE ?
                ORDER BY C.Curso ASC, C.Ano DESC
            ''', [termo, termo]).fetchall()

        if tipo in ('todos', 'areas'):
            resultados_areas_formacao = db.execute('''
                SELECT AF.*, COUNT(DISTINCT AE.CodigoAreaEspecifica) AS TotalAreasEspecificas
                FROM AREA_FORMACAO AF
                JOIN AREA_ESPECIFICA AE ON AF.CodigoArea = AE.CodigoArea
                JOIN AREA_DETALHADA AD ON AE.CodigoAreaEspecifica = AD.CodigoAreaEspecifica
                WHERE AF.Area LIKE ? OR CAST(AF.CodigoArea AS TEXT) LIKE ?
                GROUP BY AF.CodigoArea, AF.Area
                HAVING COUNT(DISTINCT AE.CodigoAreaEspecifica) > 0
                ORDER BY AF.Area ASC
            ''', [termo, termo]).fetchall()

            resultados_areas_especificas = db.execute('''
                SELECT AE.*, AF.Area, COUNT(AD.CodigoAreaDetalhada) AS TotalAreasDetalhadas
                FROM AREA_ESPECIFICA AE
                LEFT JOIN AREA_FORMACAO AF ON AE.CodigoArea = AF.CodigoArea
                JOIN AREA_DETALHADA AD ON AE.CodigoAreaEspecifica = AD.CodigoAreaEspecifica
                WHERE AE.AreaEspecifica LIKE ? OR CAST(AE.CodigoAreaEspecifica AS TEXT) LIKE ?
                GROUP BY AE.CodigoAreaEspecifica, AE.AreaEspecifica, AE.CodigoArea, AF.Area
                HAVING COUNT(AD.CodigoAreaDetalhada) > 0
                ORDER BY AE.AreaEspecifica ASC
            ''', [termo, termo]).fetchall()

            resultados_areas_detalhadas = db.execute('''
                SELECT AD.*, AE.AreaEspecifica, COUNT(*) AS TotalCursos
                FROM AREA_DETALHADA AD
                LEFT JOIN AREA_ESPECIFICA AE ON AD.CodigoAreaEspecifica = AE.CodigoAreaEspecifica
                JOIN CURSO C ON AD.CodigoAreaDetalhada = C.CodigoAreaDetalhada
                WHERE AD.AreaDetalhada LIKE ? OR CAST(AD.CodigoAreaDetalhada AS TEXT) LIKE ?
                GROUP BY AD.CodigoAreaDetalhada, AD.AreaDetalhada, AD.CodigoAreaEspecifica, AE.AreaEspecifica
                HAVING COUNT(*) > 0
                ORDER BY AD.AreaDetalhada ASC
            ''', [termo, termo]).fetchall()

    total_encontrados = (
        len(resultados_cursos)
        + len(resultados_areas_formacao)
        + len(resultados_areas_especificas)
        + len(resultados_areas_detalhadas)
    )

    return render_template(
        'pesquisa.html',
        q=q,
        tipo=tipo,
        resultados_cursos=resultados_cursos,
        resultados_areas_formacao=resultados_areas_formacao,
        resultados_areas_especificas=resultados_areas_especificas,
        resultados_areas_detalhadas=resultados_areas_detalhadas,
        total_encontrados=total_encontrados,
    )

# ==============================================================================
# 2. ENDPOINTS DE TABELAS (/T e /T/k) COM SQL PARAMETRIZADO
# ==============================================================================

# --- CURSO ---
@APP.route('/cursos')
def listar_cursos():
    data = db.execute('''
        SELECT C.*, U.UnidadeOrg, AD.AreaDetalhada
        FROM CURSO C
        LEFT JOIN UNIDADE_ORG U ON C.CodigoUO = U.CodigoUO
        LEFT JOIN AREA_DETALHADA AD ON C.CodigoAreaDetalhada = AD.CodigoAreaDetalhada
        ORDER BY C.Curso ASC, C.Ano DESC
    ''').fetchall()
    return render_template('cursos.html', data=data)

@APP.route('/cursos/<codigo_curso>/<path:ano>/<int:codigo_uo>')
def detalhe_curso(codigo_curso, ano, codigo_uo):
    curso = db.execute('''
        SELECT C.*, U.UnidadeOrg, E.CodigoEst, E.Estabelecimento, AD.AreaDetalhada
        FROM CURSO C
        LEFT JOIN UNIDADE_ORG U ON C.CodigoUO = U.CodigoUO
        LEFT JOIN ESTABELECIMENTO E ON U.CodigoEst = E.CodigoEst
        LEFT JOIN AREA_DETALHADA AD ON C.CodigoAreaDetalhada = AD.CodigoAreaDetalhada
        WHERE C.CodigoCurso = ? AND C.Ano = ? AND C.CodigoUO = ?
    ''', [codigo_curso, ano, codigo_uo]).fetchone()
    if curso is None:
        abort(404)
    return render_template('curso_detalhe.html', curso=curso)


# --- UNIDADE_ORG ---
@APP.route('/unidades_org')
def listar_unidades_org():
    data = db.execute('''
        SELECT U.*, E.Estabelecimento, M.Municipio
        FROM UNIDADE_ORG U
        LEFT JOIN ESTABELECIMENTO E ON U.CodigoEst = E.CodigoEst
        LEFT JOIN MUNICIPIO M ON U.CodigoMunicipio = M.CodigoMunicipio
        ORDER BY U.UnidadeOrg ASC
    ''').fetchall()
    return render_template('unidades_org.html', data=data)

@APP.route('/unidades_org/<int:codigo>')
def detalhe_unidade_org(codigo):
    uo = db.execute('''
        SELECT U.*, E.Estabelecimento, M.Municipio
        FROM UNIDADE_ORG U
        LEFT JOIN ESTABELECIMENTO E ON U.CodigoEst = E.CodigoEst
        LEFT JOIN MUNICIPIO M ON U.CodigoMunicipio = M.CodigoMunicipio
        WHERE U.CodigoUO = ?
    ''', [codigo]).fetchone()
    if uo is None:
        abort(404)
    cursos = db.execute('''
        SELECT CodigoCurso, Curso, Ciclo, Ano, CodigoUO
        FROM CURSO
        WHERE CodigoUO = ?
        ORDER BY Curso ASC, Ano DESC
    ''', [codigo]).fetchall()
    return render_template('unidade_org_detalhe.html', uo=uo, cursos=cursos)


# --- ESTABELECIMENTO ---
@APP.route('/estabelecimentos')
def listar_estabelecimentos():
    data = db.execute('''
        SELECT *
        FROM ESTABELECIMENTO
        ORDER BY Estabelecimento ASC
    ''').fetchall()
    return render_template('estabelecimentos.html', data=data)

@APP.route('/estabelecimentos/<int:codigo>')
def detalhe_estabelecimento(codigo):
    est = db.execute('''
        SELECT *
        FROM ESTABELECIMENTO
        WHERE CodigoEst = ?
    ''', [codigo]).fetchone()
    if est is None:
        abort(404)
    unidades = db.execute('''
        SELECT CodigoUO, UnidadeOrg
        FROM UNIDADE_ORG
        WHERE CodigoEst = ?
        ORDER BY UnidadeOrg ASC
    ''', [codigo]).fetchall()
    return render_template('estabelecimento_detalhe.html', est=est, unidades=unidades)


# --- MUNICIPIO ---
@APP.route('/municipios')
def listar_municipios():
    data = db.execute('''
        SELECT M.*, D.Distrito
        FROM MUNICIPIO M
        LEFT JOIN DISTRITO D ON M.CodigoDistrito = D.CodigoDistrito
        ORDER BY M.Municipio ASC
    ''').fetchall()
    return render_template('municipios.html', data=data)

@APP.route('/municipios/<codigo>')
def detalhe_municipio(codigo):
    municipio = db.execute('''
        SELECT M.*, D.Distrito
        FROM MUNICIPIO M
        LEFT JOIN DISTRITO D ON M.CodigoDistrito = D.CodigoDistrito
        WHERE M.CodigoMunicipio = ?
    ''', [codigo]).fetchone()
    if municipio is None:
        abort(404)
    unidades = db.execute('''
        SELECT CodigoUO, UnidadeOrg
        FROM UNIDADE_ORG
        WHERE CodigoMunicipio = ?
        ORDER BY UnidadeOrg ASC
    ''', [codigo]).fetchall()
    return render_template('municipio_detalhe.html', municipio=municipio, unidades=unidades)


# --- DISTRITO ---
@APP.route('/distritos')
def listar_distritos():
    data = db.execute('''
        SELECT D.*, R.NUTS_II, R.NUTS_III
        FROM DISTRITO D
        LEFT JOIN REGIAO R ON D.NUTSId = R.NUTSId
        ORDER BY D.Distrito ASC
    ''').fetchall()
    return render_template('distritos.html', data=data)

@APP.route('/distritos/<int:codigo>')
def detalhe_distrito(codigo):
    distrito = db.execute('''
        SELECT D.*, R.NUTS_II, R.NUTS_III
        FROM DISTRITO D
        LEFT JOIN REGIAO R ON D.NUTSId = R.NUTSId
        WHERE D.CodigoDistrito = ?
    ''', [codigo]).fetchone()
    if distrito is None:
        abort(404)
    municipios = db.execute('''
        SELECT CodigoMunicipio, Municipio
        FROM MUNICIPIO
        WHERE CodigoDistrito = ?
        ORDER BY Municipio ASC
    ''', [codigo]).fetchall()
    return render_template('distrito_detalhe.html', distrito=distrito, municipios=municipios)


# --- REGIAO ---
@APP.route('/regioes')
def listar_regioes():
    data = db.execute('''
        SELECT *
        FROM REGIAO
        ORDER BY NUTS_II ASC, NUTS_III ASC
    ''').fetchall()
    return render_template('regioes.html', data=data)

@APP.route('/regioes/<int:codigo>')
def detalhe_regiao(codigo):
    regiao = db.execute('''
        SELECT *
        FROM REGIAO
        WHERE NUTSId = ?
    ''', [codigo]).fetchone()
    if regiao is None:
        abort(404)
    distritos = db.execute('''
        SELECT CodigoDistrito, Distrito
        FROM DISTRITO
        WHERE NUTSId = ?
        ORDER BY Distrito ASC
    ''', [codigo]).fetchall()
    return render_template('regiao_detalhe.html', regiao=regiao, distritos=distritos)


# --- AREA_DETALHADA ---
@APP.route('/areas_detalhadas')
def listar_areas_detalhadas():
    data = db.execute('''
        SELECT AD.*, AE.AreaEspecifica, COUNT(*) AS TotalCursos
        FROM AREA_DETALHADA AD
        LEFT JOIN AREA_ESPECIFICA AE ON AD.CodigoAreaEspecifica = AE.CodigoAreaEspecifica
        JOIN CURSO C ON AD.CodigoAreaDetalhada = C.CodigoAreaDetalhada
        GROUP BY AD.CodigoAreaDetalhada, AD.AreaDetalhada, AD.CodigoAreaEspecifica, AE.AreaEspecifica
        HAVING COUNT(*) > 0
        ORDER BY AD.AreaDetalhada ASC
    ''').fetchall()
    return render_template('areas_detalhadas.html', data=data)

@APP.route('/areas_detalhadas/<int:codigo>')
def detalhe_area_detalhada(codigo):
    area = db.execute('''
        SELECT AD.*, AE.AreaEspecifica
        FROM AREA_DETALHADA AD
        LEFT JOIN AREA_ESPECIFICA AE ON AD.CodigoAreaEspecifica = AE.CodigoAreaEspecifica
        WHERE AD.CodigoAreaDetalhada = ?
    ''', [codigo]).fetchone()
    if area is None:
        abort(404)
    cursos = db.execute('''
        SELECT CodigoCurso, Curso, Ciclo, Ano, CodigoUO
        FROM CURSO
        WHERE CodigoAreaDetalhada = ?
        ORDER BY Curso ASC, Ano DESC
    ''', [codigo]).fetchall()
    return render_template('area_detalhada_detalhe.html', area=area, cursos=cursos)


# --- AREA_ESPECIFICA ---
@APP.route('/areas_especificas')
def listar_areas_especificas():
    data = db.execute('''
        SELECT AE.*, AF.Area, COUNT(AD.CodigoAreaDetalhada) AS TotalAreasDetalhadas
        FROM AREA_ESPECIFICA AE
        LEFT JOIN AREA_FORMACAO AF ON AE.CodigoArea = AF.CodigoArea
        JOIN AREA_DETALHADA AD ON AE.CodigoAreaEspecifica = AD.CodigoAreaEspecifica
        GROUP BY AE.CodigoAreaEspecifica, AE.AreaEspecifica, AE.CodigoArea, AF.Area
        HAVING COUNT(AD.CodigoAreaDetalhada) > 0
        ORDER BY AE.AreaEspecifica ASC
    ''').fetchall()
    return render_template('areas_especificas.html', data=data)

@APP.route('/areas_especificas/<int:codigo>')
def detalhe_area_especifica(codigo):
    area = db.execute('''
        SELECT AE.*, AF.Area
        FROM AREA_ESPECIFICA AE
        LEFT JOIN AREA_FORMACAO AF ON AE.CodigoArea = AF.CodigoArea
        WHERE AE.CodigoAreaEspecifica = ?
    ''', [codigo]).fetchone()
    if area is None:
        abort(404)
    areas_detalhadas = db.execute('''
        SELECT CodigoAreaDetalhada, AreaDetalhada
        FROM AREA_DETALHADA
        WHERE CodigoAreaEspecifica = ?
        ORDER BY AreaDetalhada ASC
    ''', [codigo]).fetchall()
    return render_template('area_especifica_detalhe.html', area=area, areas_detalhadas=areas_detalhadas)


# --- AREA_FORMACAO ---
@APP.route('/areas_formacao')
def listar_areas_formacao():
    data = db.execute('''
        SELECT AF.*, COUNT(DISTINCT AE.CodigoAreaEspecifica) AS TotalAreasEspecificas
        FROM AREA_FORMACAO AF
        JOIN AREA_ESPECIFICA AE ON AF.CodigoArea = AE.CodigoArea
        JOIN AREA_DETALHADA AD ON AE.CodigoAreaEspecifica = AD.CodigoAreaEspecifica
        GROUP BY AF.CodigoArea, AF.Area
        HAVING COUNT(DISTINCT AE.CodigoAreaEspecifica) > 0
        ORDER BY AF.Area ASC
    ''').fetchall()
    return render_template('areas_formacao.html', data=data)

@APP.route('/areas_formacao/<int:codigo>')
def detalhe_area_formacao(codigo):
    area = db.execute('''
        SELECT *
        FROM AREA_FORMACAO
        WHERE CodigoArea = ?
    ''', [codigo]).fetchone()
    if area is None:
        abort(404)
    areas_especificas = db.execute('''
        SELECT DISTINCT AE.CodigoAreaEspecifica, AE.AreaEspecifica
        FROM AREA_ESPECIFICA AE
        JOIN AREA_DETALHADA AD ON AE.CodigoAreaEspecifica = AD.CodigoAreaEspecifica
        WHERE AE.CodigoArea = ?
        ORDER BY AE.AreaEspecifica ASC
    ''', [codigo]).fetchall()
    return render_template('area_formacao_detalhe.html', area=area, areas_especificas=areas_especificas)


# ==============================================================================
# 3. ENDPOINTS DAS 10 INTERROGAÇÕES (/1 a /10)
# ==============================================================================

@APP.route('/1')
def pergunta1():
    data = db.execute('''
        SELECT CodigoCurso, Curso, Ciclo, Ano, CodigoUO
        FROM CURSO
        ORDER BY Ciclo
    ''').fetchall()
    return render_template('template1.html', data=data)

@APP.route('/2')
def pergunta2():
    data = db.execute('''
        SELECT CodigoCurso, Curso, Ciclo, Ano, CodigoUO, Total
        FROM CURSO
        WHERE Total > 500
        ORDER BY Total DESC
    ''').fetchall()
    return render_template('template2.html', data=data)

@APP.route('/3')
def pergunta3():
    data = db.execute('''
        SELECT CodigoCurso, Curso, Ano, CodigoUO, Mulheres, Total
        FROM CURSO
        WHERE Mulheres > (0.7 * Total)
        ORDER BY CodigoCurso DESC
    ''').fetchall()
    return render_template('template3.html', data=data)

@APP.route('/4')
def pergunta4():
    data = db.execute('''
        SELECT C.CodigoCurso, C.Curso, C.Ano, C.CodigoUO, E.CodigoEst, E.Estabelecimento, M.CodigoMunicipio, M.Municipio
        FROM CURSO C
        JOIN UNIDADE_ORG U ON C.CodigoUO = U.CodigoUO
        JOIN ESTABELECIMENTO E ON U.CodigoEst = E.CodigoEst
        JOIN MUNICIPIO M ON U.CodigoMunicipio = M.CodigoMunicipio
        WHERE E.Regime = 'Público'
          AND C.Curso LIKE 'Matemática%'
        ORDER BY E.Estabelecimento, M.Municipio
    ''').fetchall()
    return render_template('template4.html', data=data)

@APP.route('/5')
def pergunta5():
    data = db.execute('''
        SELECT C.CodigoCurso, C.Curso, C.Ano, C.CodigoUO, E.CodigoEst, E.Estabelecimento, M.CodigoMunicipio, M.Municipio, D.CodigoDistrito, D.Distrito, C.Estrangeiro
        FROM CURSO C
        JOIN UNIDADE_ORG U ON C.CodigoUO = U.CodigoUO
        JOIN ESTABELECIMENTO E ON U.CodigoEst = E.CodigoEst
        JOIN MUNICIPIO M ON U.CodigoMunicipio = M.CodigoMunicipio
        JOIN DISTRITO D ON M.CodigoDistrito = D.CodigoDistrito
        WHERE C.Estrangeiro > 200
        ORDER BY C.Estrangeiro DESC
    ''').fetchall()
    return render_template('template5.html', data=data)

@APP.route('/6')
def pergunta6():
    data = db.execute('''
        SELECT C.CodigoCurso, C.Curso, C.CodigoUO, C.Ano
        FROM CURSO C
        JOIN AREA_DETALHADA AD ON C.CodigoAreaDetalhada = AD.CodigoAreaDetalhada
        JOIN AREA_ESPECIFICA AE ON AD.CodigoAreaEspecifica = AE.CodigoAreaEspecifica
        JOIN AREA_FORMACAO AF ON AE.CodigoArea = AF.CodigoArea
        WHERE AF.Area = 'Artes e humanidades'
          AND C.Ano = '2019/2020'
        ORDER BY C.Curso
    ''').fetchall()
    return render_template('template6.html', data=data)

@APP.route('/7')
def pergunta7():
    data = db.execute('''
        SELECT C.CodigoCurso, C.Curso, C.Ano, C.CodigoUO, E.CodigoEst, E.Estabelecimento, M.CodigoMunicipio, M.Municipio, C.Bolseiro, C.Total
        FROM CURSO C
        JOIN UNIDADE_ORG U ON C.CodigoUO = U.CodigoUO
        JOIN ESTABELECIMENTO E ON U.CodigoEst = E.CodigoEst
        JOIN MUNICIPIO M ON U.CodigoMunicipio = M.CodigoMunicipio
        JOIN AREA_DETALHADA AD ON C.CodigoAreaDetalhada = AD.CodigoAreaDetalhada
        JOIN AREA_ESPECIFICA AE ON AD.CodigoAreaEspecifica = AE.CodigoAreaEspecifica
        JOIN AREA_FORMACAO AF ON AE.CodigoArea = AF.CodigoArea
        WHERE AF.Area LIKE '%Engenharia%'
          AND C.Bolseiro > 0.20 * C.Total
        ORDER BY C.Bolseiro DESC
    ''').fetchall()
    return render_template('template7.html', data=data)

@APP.route('/8')
def pergunta8():
    data = db.execute('''
        SELECT E.CodigoEst, E.Estabelecimento, 
               COUNT(C.CodigoCurso) AS TotalCursos, 
               SUM(C.Total) AS TotalAlunos
        FROM ESTABELECIMENTO E
        JOIN UNIDADE_ORG U ON E.CodigoEst = U.CodigoEst
        JOIN CURSO C ON U.CodigoUO = C.CodigoUO
        GROUP BY E.Estabelecimento
        ORDER BY TotalAlunos DESC
    ''').fetchall()
    return render_template('template8.html', data=data)

@APP.route('/9')
def pergunta9():
    data = db.execute('''
        SELECT C.CodigoCurso, C.Curso, C.Ano, C.CodigoUO, E.CodigoEst, E.Estabelecimento, AF.CodigoArea, AF.Area
        FROM CURSO C
        JOIN UNIDADE_ORG U ON C.CodigoUO = U.CodigoUO
        JOIN ESTABELECIMENTO E ON U.CodigoEst = E.CodigoEst
        JOIN AREA_DETALHADA AD ON C.CodigoAreaDetalhada = AD.CodigoAreaDetalhada
        JOIN AREA_ESPECIFICA AE ON AD.CodigoAreaEspecifica = AE.CodigoAreaEspecifica
        JOIN AREA_FORMACAO AF ON AE.CodigoArea = AF.CodigoArea
        WHERE AE.CodigoArea NOT IN (
            SELECT AE2.CodigoArea
            FROM CURSO C2
            JOIN AREA_DETALHADA AD2 ON C2.CodigoAreaDetalhada = AD2.CodigoAreaDetalhada
            JOIN AREA_ESPECIFICA AE2 ON AD2.CodigoAreaEspecifica = AE2.CodigoAreaEspecifica
            WHERE C2.Estrangeiro >= 100
        )
        ORDER BY C.Curso
    ''').fetchall()
    return render_template('template9.html', data=data)

@APP.route('/10')
def pergunta10():
    data = db.execute('''
        SELECT M.CodigoMunicipio, M.Municipio, 
               E.CodigoEst, E.Estabelecimento, 
               C.CodigoCurso, C.Curso, C.Ano, C.CodigoUO,
               ROUND((C.Estrangeiro * 100.0) / C.Total, 2) AS PercentagemEstrangeiros
        FROM CURSO C
        JOIN UNIDADE_ORG U ON C.CodigoUO = U.CodigoUO
        JOIN ESTABELECIMENTO E ON U.CodigoEst = E.CodigoEst
        JOIN MUNICIPIO M ON U.CodigoMunicipio = M.CodigoMunicipio
        WHERE C.Total > 100
        ORDER BY PercentagemEstrangeiros DESC
    ''').fetchall()
    return render_template('template10.html', data=data)

if __name__ == '__main__':
    db.connect()
    APP.run(host='0.0.0.0', port=9000, debug=True)
