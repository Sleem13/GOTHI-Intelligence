"""Small, bounded, locally retained report-generation jobs."""
import json
import os
import time
from hashlib import sha256
from threading import BoundedSemaphore
from uuid import UUID, uuid4

from fastapi import APIRouter, Request, Response

from .agent_scope import active_actor,facilities
from .audit import now,record
from .command_api import unavailable
from .db_adapter import is_postgres
from .governance_api import Member
from .identity import AccessError
from .reporting import Reports
from .studio_contract import StudioSpec,StudioSnapshot,capture
from .studio_worker import GenerationFailed, generate_artifact

MIMES={"pdf":"application/pdf","xlsx":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
       "pptx":"application/vnd.openxmlformats-officedocument.presentationml.presentation",
       "svg":"image/svg+xml","png":"image/png"}


def download_name(fmt: str, language: str) -> str:
    tag = "EN" if language == "en" else "AR"
    if fmt == "xlsx":
        return f"GOTHI_Executive_Performance_Report_{tag}.xlsx" if language == "en" else "GOTHI_Executive_Performance_Report.xlsx"
    if fmt == "pdf":
        return f"GOTHI_Executive_Performance_Report_{tag}.pdf"
    if fmt == "pptx":
        return f"GOTHI_Executive_Presentation_{tag}.pptx"
    if fmt == "png":
        return f"GOTHI_Executive_Infographic_{tag}.png" if language == "en" else "GOTHI_Executive_Infographic.png"
    return f"GOTHI_Executive_Infographic_{tag}.svg" if language == "en" else "GOTHI_Executive_Infographic.svg"


def initialize(store):
    with store.transaction(write=True) as db:
        if is_postgres(db):
            db.execute("""CREATE TABLE IF NOT EXISTS studio_jobs_v1(
                id TEXT PRIMARY KEY, actor TEXT NOT NULL REFERENCES users(id), state TEXT NOT NULL
                CHECK(state IN ('queued','generating','completed','cancelled','failed')),
                created BIGINT NOT NULL, expires BIGINT NOT NULL, spec TEXT NOT NULL,
                snapshot TEXT NOT NULL, artifact BYTEA, digest TEXT, started_at BIGINT)""")
            db.execute("ALTER TABLE studio_jobs_v1 ADD COLUMN IF NOT EXISTS started_at BIGINT")
        else:
            db.execute("""CREATE TABLE IF NOT EXISTS studio_jobs_v1(
                id TEXT PRIMARY KEY, actor TEXT NOT NULL REFERENCES users(id), state TEXT NOT NULL
                CHECK(state IN ('queued','generating','completed','cancelled','failed')),
                created INTEGER NOT NULL, expires INTEGER NOT NULL, spec TEXT NOT NULL,
                snapshot TEXT NOT NULL, artifact BLOB, digest TEXT)""")
            if "started_at" not in {row[1] for row in db.execute("PRAGMA table_info(studio_jobs_v1)")}:
                db.execute("ALTER TABLE studio_jobs_v1 ADD COLUMN started_at INTEGER")
        db.execute("CREATE INDEX IF NOT EXISTS studio_actor ON studio_jobs_v1(actor,created)")
        db.execute("CREATE INDEX IF NOT EXISTS studio_expiry ON studio_jobs_v1(expires)")


def router(store):
    api=APIRouter(prefix="/v1/studio")
    workers=BoundedSemaphore(2)
    retention=int(os.getenv("GOTHI_STUDIO_RETENTION_MINUTES","60"))
    if not 1<=retention<=1440:
        raise ValueError("Studio retention must be 1..1440 minutes")
    timeout=int(os.getenv("GOTHI_STUDIO_RENDER_TIMEOUT_SECONDS","60"))
    if not 1<=timeout<=120:
        raise ValueError("Studio rendering timeout must be 1..120 seconds")
    def cleanup(db):
        # A previous app process may have exited after claiming a job.
        db.execute("""UPDATE studio_jobs_v1 SET state='failed'
                      WHERE state='generating' AND (started_at IS NULL OR started_at<=?)""",
                   (int(time.time())-timeout-5,))
        db.execute("DELETE FROM studio_jobs_v1 WHERE expires<=?",(int(time.time()),))
    def authorized(db,actor,spec):
        user=active_actor(db,actor)
        version,raw,_=Reports(store).load(db,str(spec.report_id),spec.version,user)
        required=json.loads(raw)["run"]["scope"]["expected_units"]
        if version.status!="APPROVED" or not set(required)<=set(facilities(db,user)):
            raise unavailable()
        return sha256(raw.encode()).hexdigest()
    def get(db,actor,job):
        row=db.execute("SELECT state,spec,snapshot,digest FROM studio_jobs_v1 WHERE id=? AND actor=? AND expires>?",
                       (str(job),actor,int(time.time()))).fetchone()
        if row is None:raise unavailable()
        snap=StudioSnapshot.model_validate_json(row[2])
        digest=authorized(db,actor,snap.spec)
        if digest!=snap.evidence_sha256:raise unavailable()
        return row[0],snap,row[3]
    @api.post("/preview")
    def preview(user:Member,spec:StudioSpec):
        with store.transaction() as db:
            authorized(db,user.id,spec)
            return capture(db,user.id,spec,now())
    @api.post("/jobs",status_code=201)
    def create(request:Request,user:Member,spec:StudioSpec):
        with store.transaction(write=True) as db:
            cleanup(db)
            authorized(db,user.id,spec)
            if db.execute("SELECT COUNT(*) FROM studio_jobs_v1").fetchone()[0]>=100:
                raise AccessError(429,"studio_capacity","Local job capacity reached.")
            snap=capture(db,user.id,spec,now())
            job=str(uuid4());t=int(time.time())
            db.execute("INSERT INTO studio_jobs_v1(id,actor,state,created,expires,spec,snapshot,artifact,digest) VALUES(?,?,'queued',?,?,?,?,NULL,NULL)",
                       (job,user.id,t,t+retention*60,spec.model_dump_json(),snap.model_dump_json()))
            record(db,user.id,request.state.correlation,"studio.queued",job)
        return {"id":job,"state":"queued"}
    @api.get("/jobs")
    def history(user:Member):
        with store.transaction(write=True) as db:
            cleanup(db)
            result=[]
            for job,created in db.execute("SELECT id,created FROM studio_jobs_v1 WHERE actor=? ORDER BY created DESC,id DESC",(user.id,)):
                try:state,snap,digest=get(db,user.id,job)
                except AccessError:continue
                result.append(dict(id=job,state=state,format=snap.spec.format,title=snap.title,created=created,sha256=digest))
            return result
    @api.post("/jobs/{job}/cancel")
    def cancel(job:UUID,user:Member):
        with store.transaction(write=True) as db:
            state,_,_=get(db,user.id,job)
            if state not in ("queued","generating","cancelled"):raise AccessError(409,"studio_state","Job already finished.")
            db.execute("UPDATE studio_jobs_v1 SET state='cancelled' WHERE id=?",(str(job),))
        return {"id":str(job),"state":"cancelled"}
    @api.post("/jobs/{job}/generate")
    def generate(job:UUID,user:Member,request:Request):
        if not workers.acquire(blocking=False):raise AccessError(429,"studio_busy","Please retry shortly.")
        try:
            with store.transaction(write=True) as db:
                cleanup(db)
                state,snap,digest=get(db,user.id,job)
                if state=="completed":return {"state":state,"sha256":digest}
                if state!="queued":raise AccessError(409,"studio_state","Job cannot be generated.")
                db.execute("UPDATE studio_jobs_v1 SET state='generating',started_at=? WHERE id=?",(int(time.time()),str(job)))
            try:
                data=generate_artifact(snap,timeout)
                digest=sha256(data).hexdigest()
                with store.transaction(write=True) as db:
                    state,_,_=get(db,user.id,job)
                    if state!="generating":raise AccessError(409,"studio_state","Job cancelled.")
                    db.execute("UPDATE studio_jobs_v1 SET state='completed',artifact=?,digest=? WHERE id=?",(data,digest,str(job)))
                    record(db,user.id,request.state.correlation,"studio.generated",str(job),
                           sha256=digest,format=snap.spec.format,language=snap.spec.language,
                           classification=snap.data_classification)
            except Exception as exc:
                with store.transaction(write=True) as db:
                    db.execute("UPDATE studio_jobs_v1 SET state='failed' WHERE id=? AND state='generating'",(str(job),))
                if isinstance(exc,GenerationFailed):
                    raise AccessError(503,"studio_render_failed","Generation failed. Create a new job to retry.") from None
                raise
            return {"id":str(job),"state":"completed","sha256":digest}
        finally:workers.release()
    @api.get("/jobs/{job}/download")
    def download(job:UUID,user:Member,request:Request):
        with store.transaction(write=True) as db:
            state,snap,digest=get(db,user.id,job)
            if state!="completed":raise AccessError(409,"studio_state","Output is unavailable.")
            raw_data=db.execute("SELECT artifact FROM studio_jobs_v1 WHERE id=?",(str(job),)).fetchone()[0]
            data=bytes(raw_data) if raw_data is not None else b""
            if not data or sha256(data).hexdigest()!=digest:raise unavailable()
            record(db,user.id,request.state.correlation,"studio.download",str(job),
                   sha256=digest,format=snap.spec.format,language=snap.spec.language)
        fmt=snap.spec.format
        filename=download_name(fmt, snap.spec.language)
        return Response(data,media_type=MIMES[fmt],headers={"Content-Disposition":f'attachment; filename="{filename}"',
            "Cache-Control":"no-store","Content-Security-Policy":"default-src 'none'; sandbox","X-Content-Type-Options":"nosniff"})
    return api
