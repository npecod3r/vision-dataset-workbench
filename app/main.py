from contextlib import asynccontextmanager
import json, sqlite3
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

DB = Path(__file__).parent.parent / "workbench.sqlite3"
def connect():
    db = sqlite3.connect(DB); db.row_factory = sqlite3.Row; return db
@asynccontextmanager
async def lifespan(app):
    with connect() as db:
        db.executescript("""CREATE TABLE IF NOT EXISTS datasets(id INTEGER PRIMARY KEY, name TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS images(id INTEGER PRIMARY KEY, dataset_id INTEGER NOT NULL REFERENCES datasets(id), uri TEXT NOT NULL, width INTEGER NOT NULL, height INTEGER NOT NULL, tags TEXT NOT NULL DEFAULT '[]');
        CREATE TABLE IF NOT EXISTS annotations(id INTEGER PRIMARY KEY, image_id INTEGER NOT NULL REFERENCES images(id), kind TEXT NOT NULL, label TEXT NOT NULL, points TEXT NOT NULL);""")
    yield
app = FastAPI(title="Vision Dataset Workbench Demo", lifespan=lifespan)
class DatasetIn(BaseModel): name: str = Field(min_length=1, max_length=120)
class ImageIn(BaseModel): uri: str; width: int = Field(gt=0); height: int = Field(gt=0); tags: list[str] = []
class AnnotationIn(BaseModel): kind: str; label: str; points: list[list[float]]
@app.post('/datasets')
def create_dataset(body: DatasetIn):
    with connect() as db:
        cur=db.execute('INSERT INTO datasets(name) VALUES(?)',(body.name,)); return {'id':cur.lastrowid,'name':body.name}
@app.post('/datasets/{dataset_id}/images')
def add_image(dataset_id:int, body:ImageIn):
    with connect() as db:
        if not db.execute('SELECT 1 FROM datasets WHERE id=?',(dataset_id,)).fetchone(): raise HTTPException(404,'Dataset not found')
        cur=db.execute('INSERT INTO images(dataset_id,uri,width,height,tags) VALUES(?,?,?,?,?)',(dataset_id,body.uri,body.width,body.height,json.dumps(body.tags)))
        return {'id':cur.lastrowid,**body.model_dump()}
@app.get('/datasets/{dataset_id}/images')
def list_images(dataset_id:int, labeled:bool|None=None, tag:str|None=None, min_width:int=Query(0,ge=0)):
    sql='SELECT i.*, EXISTS(SELECT 1 FROM annotations a WHERE a.image_id=i.id) labeled FROM images i WHERE dataset_id=? AND width>=?'; args=[dataset_id,min_width]
    if labeled is not None: sql+=' AND EXISTS(SELECT 1 FROM annotations a WHERE a.image_id=i.id)=?'; args.append(int(labeled))
    with connect() as db: rows=[dict(r) for r in db.execute(sql,args)]
    result=[]
    for row in rows:
        row['tags']=json.loads(row['tags'])
        if tag is None or tag in row['tags']: result.append(row)
    return result
@app.post('/images/{image_id}/annotations')
def annotate(image_id:int, body:AnnotationIn):
    if body.kind not in {'box','polygon'}: raise HTTPException(422,'kind must be box or polygon')
    if body.kind=='box' and (len(body.points)!=2 or any(len(p)!=2 for p in body.points)): raise HTTPException(422,'box requires two [x,y] corners')
    if body.kind=='polygon' and (len(body.points)<3 or any(len(p)!=2 for p in body.points)): raise HTTPException(422,'polygon requires at least three [x,y] points')
    if any(not 0<=v<=1 for point in body.points for v in point): raise HTTPException(422,'coordinates must be normalized to [0,1]')
    with connect() as db:
        if not db.execute('SELECT 1 FROM images WHERE id=?',(image_id,)).fetchone(): raise HTTPException(404,'Image not found')
        cur=db.execute('INSERT INTO annotations(image_id,kind,label,points) VALUES(?,?,?,?)',(image_id,body.kind,body.label,json.dumps(body.points)))
        return {'id':cur.lastrowid,'image_id':image_id,**body.model_dump()}
