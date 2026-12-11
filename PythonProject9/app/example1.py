# Import sqlite3 module 
import sqlite3 

# Connect to database
conn = sqlite3.connect('db.db')

# Create a cursor for SQL commands
cur = conn.cursor()
cur.row_factory = sqlite3.Row

# Execute query
res = cur.execute(
    '''
    SELECT Curso, Ciclo 
    FROM CURSO
    ORDER BY Curso
    ''')

# Fetch all results and use them for something
data = res.fetchall()
for row in data:
    print('Curso:', row['curso'], ':: Ciclo:', row['ciclo'])
    # Alternatively we can use indexes:
    #  print('title:', row[0], 'year:', row[1])


import sqlite3

conn = sqlite3.connect('cursos.db')
cur = conn.cursor()
cur.row_factory = sqlite3.Row

res = cur.execute(
    '''
    SELECT CodigoCurso, Curso, Mulheres, Total
    FROM CURSO
    WHERE Mulheres > (Total * 0.7)
    ORDER BY CodigoCurso DESC
    ''')

data = res.fetchall()
for row in data:
    print('Código:', row['CodigoCurso'], ':: Curso:', row['Curso'], ':: Mulheres:', row['Mulheres'], ':: Total:', row['Total'])

conn.close()



   


