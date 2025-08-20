from flask import Flask, render_template, request, redirect, url_for, flash
from pymongo import MongoClient
from bson import ObjectId
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'tu_clave_secreta_aqui'

# Conexión a MongoDB
client = MongoClient('mongodb://localhost:27017/')
db = client['DB_Notas']

# Funciones de ayuda
def calcular_promedio(tareas):
    if not tareas:
        return 0
    total_obtenido = sum(t['puntos_obtenidos'] for t in tareas)
    total_posible = sum(t['puntos_posibles'] for t in tareas)
    return (total_obtenido / total_posible) * 100 if total_posible > 0 else 0

# Modificar la ruta principal para redirigir si no hay estudiante
@app.route('/')
def index():
    estudiante = db.estudiantes.find_one()
    
    # Si no hay estudiante registrado, mostrar solo el formulario
    if not estudiante:
        return render_template('index.html', estudiante=None)
    
    # Resto de la lógica normal
    materias = list(db.materias.find())
    
    for materia in materias:
        materia['promedio'] = calcular_promedio(materia.get('tareas', []))
    
    todas_tareas = [t for m in materias for t in m.get('tareas', [])]
    promedio_general = calcular_promedio(todas_tareas)
    
    return render_template('index.html', 
                         estudiante=estudiante,
                         materias=materias,
                         promedio_general=promedio_general)

# Gestión del estudiante - Versión mejorada
@app.route('/estudiante', methods=['GET', 'POST'])
def gestion_estudiante():
    estudiante = db.estudiantes.find_one()
    
    if request.method == 'POST':
        datos = {
            'nombre': request.form['nombre'],
            'año': int(request.form['año']),
            'semestre': int(request.form['semestre']),
            'beca': {
                'tipo': request.form.get('tipo_beca', 'Ninguna'),
                'porcentaje': float(request.form.get('porcentaje_beca', 0)),
                'promedioMinimo': float(request.form.get('promedioMinimo', 0))
            }
        }
        
        # Validaciones adicionales
        if datos['beca']['tipo'] != 'Ninguna' and datos['beca']['porcentaje'] <= 0:
            flash('Debe especificar un porcentaje de beca válido', 'error')
            return render_template('estudiante.html', estudiante=estudiante)
        
        if estudiante:
            db.estudiantes.update_one({'_id': estudiante['_id']}, {'$set': datos})
            flash('Datos del estudiante actualizados correctamente', 'success')
        else:
            db.estudiantes.insert_one(datos)
            flash('Estudiante registrado correctamente', 'success')
        
        return redirect(url_for('index'))
    
    return render_template('estudiante.html', estudiante=estudiante)

# Gestión de materias
@app.route('/materias')
def listar_materias():
    materias = list(db.materias.find())
    return render_template('materias.html', materias=materias)

@app.route('/materias/agregar', methods=['POST'])
def agregar_materia():
    nombre = request.form['nombre']
    if db.materias.find_one({'nombre': nombre}):
        flash('Ya existe una materia con ese nombre', 'error')
    else:
        db.materias.insert_one({
            'nombre': nombre,
            'tareas': [],
            'fecha_creacion': datetime.now()
        })
        flash('Materia agregada correctamente', 'success')
    return redirect(url_for('listar_materias'))

@app.route('/graficas')
def graficas():
    estudiante = db.estudiantes.find_one()
    if not estudiante:
        flash('Primero debe registrar sus datos', 'warning')
        return redirect(url_for('gestion_estudiante'))
    
    materias = list(db.materias.find())
    nombres_materias = []
    promedios_materias = []
    tareas_count = []
    
    for materia in materias:
        promedio = calcular_promedio(materia.get('tareas', []))
        nombres_materias.append(materia['nombre'])
        promedios_materias.append(promedio)
        tareas_count.append(len(materia.get('tareas', [])))
    
    return render_template('graficas.html',
                         materias=nombres_materias,
                         promedios=promedios_materias,
                         tareas_count=tareas_count)

@app.route('/materias/eliminar/<id_materia>')
def eliminar_materia(id_materia):
    db.materias.delete_one({'_id': ObjectId(id_materia)})
    flash('Materia eliminada correctamente', 'success')
    return redirect(url_for('listar_materias'))

# Gestión de tareas
@app.route('/materias/<id_materia>')
def ver_tareas(id_materia):
    materia = db.materias.find_one({'_id': ObjectId(id_materia)})
    if not materia:
        flash('Materia no encontrada', 'error')
        return redirect(url_for('index'))
    
    promedio = calcular_promedio(materia.get('tareas', []))
    estudiante = db.estudiantes.find_one()
    
    # Verificar requisitos de beca si aplica
    alerta_beca = None
    if estudiante and estudiante['beca']['promedioMinimo'] > 0:
        if promedio < estudiante['beca']['promedioMinimo']:
            alerta_beca = {
                'mensaje': '¡ALERTA! No cumples con el promedio mínimo de tu beca',
                'tipo': 'danger'
            }
        else:
            alerta_beca = {
                'mensaje': 'Cumples con los requisitos de tu beca',
                'tipo': 'success'
            }
    
    return render_template('tareas.html', 
                         materia=materia,
                         promedio=promedio,
                         alerta_beca=alerta_beca)

@app.route('/materias/<id_materia>/agregar-tarea', methods=['POST'])
def agregar_tarea(id_materia):
    tarea = {
        '_id': ObjectId(),
        'nombre': request.form['nombre'],
        'puntos_obtenidos': float(request.form['puntos_obtenidos']),
        'puntos_posibles': float(request.form['puntos_posibles']),
        'fecha': datetime.now()
    }
    
    db.materias.update_one(
        {'_id': ObjectId(id_materia)},
        {'$push': {'tareas': tarea}}
    )
    flash('Tarea agregada correctamente', 'success')
    return redirect(url_for('ver_tareas', id_materia=id_materia))

@app.route('/materias/<id_materia>/eliminar-tarea/<id_tarea>')
def eliminar_tarea(id_materia, id_tarea):
    db.materias.update_one(
        {'_id': ObjectId(id_materia)},
        {'$pull': {'tareas': {'_id': ObjectId(id_tarea)}}}
    )
    flash('Tarea eliminada correctamente', 'success')
    return redirect(url_for('ver_tareas', id_materia=id_materia))

# Editar materia
@app.route('/materias/editar/<id_materia>', methods=['GET', 'POST'])
def editar_materia(id_materia):
    materia = db.materias.find_one({'_id': ObjectId(id_materia)})
    
    if request.method == 'POST':
        nuevo_nombre = request.form['nombre']
        
        # Verificar si el nuevo nombre ya existe (excepto para esta materia)
        if db.materias.find_one({'nombre': nuevo_nombre, '_id': {'$ne': ObjectId(id_materia)}}):
            flash('Ya existe una materia con ese nombre', 'error')
        else:
            db.materias.update_one(
                {'_id': ObjectId(id_materia)},
                {'$set': {'nombre': nuevo_nombre}}
            )
            flash('Materia actualizada correctamente', 'success')
            return redirect(url_for('listar_materias'))
    
    return render_template('editar_materia.html', materia=materia)

# Editar tarea
@app.route('/materias/<id_materia>/editar-tarea/<id_tarea>', methods=['GET', 'POST'])
def editar_tarea(id_materia, id_tarea):
    materia = db.materias.find_one({'_id': ObjectId(id_materia)})
    tarea = next((t for t in materia['tareas'] if str(t['_id']) == id_tarea), None)
    
    if not tarea:
        flash('Tarea no encontrada', 'error')
        return redirect(url_for('ver_tareas', id_materia=id_materia))
    
    if request.method == 'POST':
        tarea_actualizada = {
            'nombre': request.form['nombre'],
            'puntos_obtenidos': float(request.form['puntos_obtenidos']),
            'puntos_posibles': float(request.form['puntos_posibles'])
        }
        
        # Actualizar la tarea específica en el array
        db.materias.update_one(
            {'_id': ObjectId(id_materia), 'tareas._id': ObjectId(id_tarea)},
            {'$set': {
                'tareas.$.nombre': tarea_actualizada['nombre'],
                'tareas.$.puntos_obtenidos': tarea_actualizada['puntos_obtenidos'],
                'tareas.$.puntos_posibles': tarea_actualizada['puntos_posibles']
            }}
        )
        
        flash('Tarea actualizada correctamente', 'success')
        return redirect(url_for('ver_tareas', id_materia=id_materia))
    
    return render_template('editar_tarea.html', 
                         materia=materia,
                         tarea=tarea,
                         id_materia=id_materia)

if __name__ == '__main__':
    app.run(debug=True)
