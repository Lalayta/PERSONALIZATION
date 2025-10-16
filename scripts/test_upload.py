import argparse, json, logging
from pathlib import Path
from typing import Optional, List, Dict

from scripts.aipublic_interface.get_session import SessionManager
from scripts.aipublic_interface.file_upload_client import FileUploadClient
from scripts.aipublic_interface.knowledge_cut_client import KnowledgeCutClient
from scripts.aipublic_interface.knowledge_list_client import KnowledgeListClient

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")


def login_session(env: str, user: str):
    sm = SessionManager(env=env)
    sid = sm.get_session_id(user)
    if not sid:
        raise SystemExit("获取 SESSION_ID 失败")
    sm.session.cookies.set("SESSION_ID", sid)
    sm.session.trust_env = False
    logging.info("[登录OK] 会话已就绪")
    return sm

def build_upload_result_from_ffs(ffs_id: str, file_path: Optional[str], name_override: Optional[str] = None) -> dict:
    name, file_name, ftype = "document", "document.pdf", "pdf"
    if file_path:
        p = Path(file_path)
        name, file_name = p.stem, p.name
        ftype = (p.suffix.lstrip(".") or "pdf").lower()
    if name_override:
        name = name_override
    return {
        "ffs_id": ffs_id,
        "name": name,
        "type": ftype,
        "file_name": file_name,
        "storageForm": "knowledge",
    }


def parse_knowledge_id(cut_resp) -> Optional[str]:
    """兼容多种返回结构"""
    try:
        d = cut_resp if isinstance(cut_resp, dict) else cut_resp.json()
    except Exception:
        try:
            d = json.loads(cut_resp)
        except Exception:
            return None
    data = d.get("data") or d
    if isinstance(data, (int, str)):
        return str(data)
    for k in ("knowledgeId", "id", "knowledge_id"):
        if isinstance(data, dict) and data.get(k):
            return str(data[k])
    return None


# upload 
def cmd_upload(args):
    sm = login_session(args.env, args.user)
    uploader = FileUploadClient(env=args.env, session=sm.session)
    res = uploader.upload_file(args.file)
    print(json.dumps(res, ensure_ascii=False, indent=2))


# cut 
def cmd_cut(args):
    sm = login_session(args.env, args.user)
    cutter = KnowledgeCutClient(env=args.env, session=sm.session)

    if args.ffs_id:
        upload_result = build_upload_result_from_ffs(args.ffs_id, args.file, args.name)
        logging.info(f"[切片] 使用已有 ffs_id={args.ffs_id}")
    else:
        uploader = FileUploadClient(env=args.env, session=sm.session)
        logging.info(f"[上传] {args.file}")
        upload_result = uploader.upload_file(args.file)
        logging.info(f"[上传结果] {upload_result}")
        assert upload_result and upload_result.get("ffs_id"), "上传失败，未拿到 ffs_id"
        if args.name:
            upload_result["name"] = args.name

    if not upload_result.get("storageForm"):
        upload_result["storageForm"] = "knowledge"

    res = cutter.knowledge_cut(
        upload_result=upload_result,
        knowledge_base_id=args.kb,
        max_slice_length=args.max_slice_len,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    kid = parse_knowledge_id(res)
    if kid:
        logging.info(f"[提示] 文档ID = {kid}，后续 list 用 --doc-id {kid}")


#  list 
def cmd_list(args):
    sm = login_session(args.env, args.user)
    lister = KnowledgeListClient(env=args.env, session=sm.session)

    if getattr(lister, "list_by_doc_id", None):
        data = lister.list_by_doc_id(args.doc_id, page_no=args.page_no, page_size=args.page_size)
        print(json.dumps(data or {}, ensure_ascii=False, indent=2))
    else:
        url = f"{lister.base_url}/knowledge-base/slice-list-non-structed"
        r = lister.session.get(
            url,
            params={"knowledgeId": args.doc_id, "pageNo": args.page_no, "pageSize": args.page_size},
            # headers=lister.headers,  
            verify=False,
        )
        try:
            j = r.json()
        except Exception:
            j = {"text": r.text}
        items = (j.get("data") or {}).get("items") or []
        logging.info(f"[成功] 查询成功，返回 {len(items)} 条结果")
        print(json.dumps(j, ensure_ascii=False, indent=2))


# batch upload 
def iter_files(base_dir: Path, patterns: List[str], recurse: bool) -> List[Path]:
    collected = []
    for pat in patterns:
        if recurse:
            collected.extend(base_dir.rglob(pat))
        else:
            collected.extend(base_dir.glob(pat))
  
    uniq = sorted({p.resolve() for p in collected if p.is_file()})
    return uniq


def cmd_batch(args):
    base = Path(args.dir).expanduser().resolve()
    if not base.exists():
        raise SystemExit(f"目录不存在：{base}")

    # 解析通配符
    patterns = [s.strip() for s in (args.pattern or "").split(",") if s.strip()]
    if not patterns:
        patterns = ["*.pdf", "*.doc", "*.docx", "*.ppt", "*.pptx", "*.xls", "*.xlsx", "*.txt"]

    files = iter_files(base, patterns, args.recurse)
    if not files:
        logging.warning(f"[提示] 未匹配到任何文件，目录={base}，pattern={patterns}")
        return

    logging.info(f"[批量] 预计处理 {len(files)} 个文件")
    sm = login_session(args.env, args.user)
    uploader = FileUploadClient(env=args.env, session=sm.session)
    cutter = KnowledgeCutClient(env=args.env, session=sm.session)

    results: List[Dict] = []
    ok, fail = 0, 0

    for i, fp in enumerate(files, 1):
        try:
            logging.info(f"[{i}/{len(files)}] 上传: {fp}")
            up = uploader.upload_file(str(fp))
            if not up or not up.get("ffs_id"):
                raise RuntimeError(f"上传失败：返回={up}")
            
            up["name"] = (args.name_prefix or "") + fp.stem
           
            if not up.get("storageForm"):
                up["storageForm"] = "knowledge"

            cut_resp = cutter.knowledge_cut(
                upload_result=up,
                knowledge_base_id=args.kb,
                max_slice_length=args.max_slice_len,
            )
            kid = parse_knowledge_id(cut_resp)
            logging.info(f"[切片OK] {fp.name} -> knowledgeId={kid or '未知'}")

            results.append({
                "file": str(fp),
                "ffs_id": up.get("ffs_id"),
                "knowledgeId": kid,
                "cut_response": cut_resp if isinstance(cut_resp, dict) else getattr(cut_resp, "text", str(cut_resp)),
            })
            ok += 1
        except Exception as e:
            logging.error(f"[切片失败] {fp.name}: {e}")
            results.append({
                "file": str(fp),
                "error": str(e),
            })
            fail += 1

    summary = {"total": len(files), "success": ok, "failed": fail, "items": results}
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    if args.out:
        outp = Path(args.out).expanduser().resolve()
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        logging.info(f"[保存] 结果已写入 {outp}")


def main():
    ap = argparse.ArgumentParser(prog="test_upload", description="KB接入工具（upload / cut / list / batch）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--env", default="prod")
    common.add_argument("--user", default="gexinyi0212")

    # upload
    ap_up = sub.add_parser("upload", parents=[common], help="上传文件，返回 ffs_id")
    ap_up.add_argument("--file", required=True, help="本地文件路径")
    ap_up.set_defaults(func=cmd_upload)

    # cut
    ap_cut = sub.add_parser("cut", parents=[common], help="把文件切片接入知识库")
    ap_cut.add_argument("--kb", type=int, required=True, help="知识库ID")
    g = ap_cut.add_mutually_exclusive_group(required=True)
    g.add_argument("--ffs-id", help="已上传文件的 ffs_id")
    g.add_argument("--file", help="若未上传，可传文件路径，命令会先上传再切片")
    ap_cut.add_argument("--name", help="覆盖知识名称")
    ap_cut.add_argument("--max-slice-len", type=int, default=800)
    ap_cut.set_defaults(func=cmd_cut)

    # list
    ap_list = sub.add_parser("list", parents=[common], help="按文档ID查询切片")
    ap_list.add_argument("--doc-id", type=int, required=True, help="文档ID")
    ap_list.add_argument("--page-no", type=int, default=1)
    ap_list.add_argument("--page-size", type=int, default=20)
    ap_list.set_defaults(func=cmd_list)

    # batch
    ap_b = sub.add_parser("batch", parents=[common], help="批量上传并切片目录中的文档")
    ap_b.add_argument("--kb", type=int, required=True, help="知识库ID")
    ap_b.add_argument("--dir", required=True, help="要批量处理的目录")
    ap_b.add_argument("--pattern", default="*.pdf,*.doc,*.docx,*.ppt,*.pptx,*.xls,*.xlsx,*.txt",
                      help="通配符，支持 rglob")
    ap_b.add_argument("--recurse", action="store_true", help="递归子目录")
    ap_b.add_argument("--name-prefix", default="", help="增加统一前缀")
    ap_b.add_argument("--max-slice-len", type=int, default=800)
    ap_b.add_argument("--out", help="批量结果保存为 JSON")
    ap_b.set_defaults(func=cmd_batch)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()


# 单文件：
# python -m test_upload cut --kb 61194 --file "C:\Users\gexinyi0212\Desktop\knowledgerestesting\knowledgerestesting-master\input\I\7000\7000服务号.pdf" --name "7000服务号"
#
# 批量上传：
# python -m test_upload batch --kb 61194 --dir "C:\Users\gexinyi0212\Desktop\knowledgerestesting\knowledgerestesting-master\input\I\8000" --recurse --pattern "*.pdf,*.docx,*.pptx" --out "C:\Users\gexinyi0212\Desktop\knowledgerestesting\knowledgerestesting-master\output\batch_result.json"
