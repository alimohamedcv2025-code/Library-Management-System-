"""Whitelisted catalog CRUD; SQL identifiers never come from request data."""
from db import fetch_all, transaction, required_text, positive_id

# (primary key, [(column, maximum length, required, is_foreign_key)])
CATALOGS = {
    "author": ("author_code", [("author_name",100,True,False),("author_subject",100,False,False),("author_qualification",100,False,False)]),
    "publisher": ("publisher_code", [("publisher_name",100,True,False),("publisher_country",60,False,False)]),
    "vendor": ("vendor_code", [("contact_no",20,False,False)]),
    "library": ("library_id", [("library_name",100,True,False),("library_address",255,False,False),("contact_no",20,False,False),("admin_id",0,False,True)]),
    "employee": ("emp_id", [("emp_name",100,True,False),("designation",50,False,False),("admin_id",0,False,True)]),
    "admin": ("admin_id", [("admin_name",100,True,False),("contact_no",20,False,False)]),
}

def list_catalog(kind):
    pk, fields = CATALOGS[kind]
    columns = ",".join([pk]+[f[0] for f in fields])
    return fetch_all(f"SELECT {columns} FROM dbo.[{kind}] ORDER BY {pk}")[1]

def save_catalog(kind, form, record_id=None):
    pk, fields=CATALOGS[kind]
    values=[positive_id(form.get(n),n,optional=not required) if fk else
            required_text(form.get(n),n,size,not required) for n,size,required,fk in fields]
    with transaction() as cur:
        if record_id:
            assignments=",".join(f"[{n}]=?" for n,*_ in fields)
            cur.execute(f"UPDATE dbo.[{kind}] SET {assignments} WHERE {pk}=?",(*values,positive_id(record_id,pk)))
            if cur.rowcount!=1:
                raise ValueError("Record not found.")
        else:
            columns=",".join(f"[{n}]" for n,*_ in fields)
            marks=",".join("?" for _ in fields)
            cur.execute(f"INSERT INTO dbo.[{kind}] ({columns}) VALUES ({marks})",values)

def delete_catalog(kind, record_id):
    pk,_=CATALOGS[kind]
    with transaction() as cur:
        cur.execute(f"DELETE FROM dbo.[{kind}] WHERE {pk}=?",positive_id(record_id,pk))
        if cur.rowcount!=1:
            raise ValueError("Record not found.")
