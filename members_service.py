from db import fetch_all, transaction, required_text


def list_members(search=""):
    sql = """
        SELECT
            m.mem_id,
            m.f_name,
            m.l_name,
            CONCAT(m.f_name, ' ', m.l_name) AS full_name,
            m.mem_type,
            m.state,
            m.city,
            m.pin_code,
            COALESCE(
                STRING_AGG(mc.contact_no, ', ') WITHIN GROUP (ORDER BY mc.contact_no),
                ''
            ) AS contacts
        FROM dbo.member AS m
        LEFT JOIN dbo.member_contact AS mc ON m.mem_id = mc.mem_id
        WHERE (
            ? = ''
            OR m.f_name LIKE '%' + ? + '%'
            OR m.l_name LIKE '%' + ? + '%'
            OR CONCAT(m.f_name, ' ', m.l_name) LIKE '%' + ? + '%'
            OR m.mem_type LIKE '%' + ? + '%'
            OR m.city LIKE '%' + ? + '%'
            OR m.state LIKE '%' + ? + '%'
            OR m.pin_code LIKE '%' + ? + '%'
            OR EXISTS (SELECT 1 FROM dbo.member_contact x WHERE x.mem_id=m.mem_id AND x.contact_no LIKE '%' + ? + '%')
        )
        GROUP BY
            m.mem_id,
            m.f_name,
            m.l_name,
            m.mem_type,
            m.state,
            m.city,
            m.pin_code
        ORDER BY m.mem_id DESC;
    """
    _, rows = fetch_all(sql, (search, search, search, search, search, search, search, search, search))
    return rows



def _values(f_name,l_name,mem_type,state,city,pin_code):
    return (required_text(f_name,"First name",50),required_text(l_name,"Last name",50),
            required_text(mem_type,"Member type",30,True),required_text(state,"State",50,True),
            required_text(city,"City",50,True),required_text(pin_code,"PIN",10,True))

def _contacts(cur, mid, contact_no):
    if contact_no is None:
        return
    contacts = {required_text(c,"Contact",20) for c in contact_no.split(",") if c.strip()}
    cur.execute("DELETE FROM dbo.member_contact WHERE mem_id=?",mid)
    for c in sorted(contacts):
        cur.execute("INSERT INTO dbo.member_contact(mem_id,contact_no) VALUES (?,?)",mid,c)

def add_member(f_name,l_name,mem_type,state="",city="",pin_code="",contact_no=""):
    values = _values(f_name,l_name,mem_type,state,city,pin_code)
    with transaction() as cur:
        cur.execute("INSERT INTO dbo.member(f_name,l_name,mem_type,state,city,pin_code) OUTPUT INSERTED.mem_id VALUES (?,?,?,?,?,?)",values)
        mid=cur.fetchone()[0]
        _contacts(cur,mid,contact_no)
        return mid

def update_member(mem_id,f_name,l_name,mem_type,state="",city="",pin_code="",contact_no=None):
    values = _values(f_name,l_name,mem_type,state,city,pin_code)
    with transaction() as cur:
        cur.execute("UPDATE dbo.member SET f_name=?,l_name=?,mem_type=?,state=?,city=?,pin_code=? WHERE mem_id=?",(*values,mem_id))
        if cur.rowcount != 1:
            raise ValueError("Member not found.")
        _contacts(cur,mem_id,contact_no)
        return 1

def delete_member(mem_id):
    with transaction() as cur:
        cur.execute("SELECT mem_id FROM dbo.member WITH (UPDLOCK,HOLDLOCK) WHERE mem_id=?",mem_id)
        if not cur.fetchone():
            raise ValueError("Member not found.")
        cur.execute("SELECT TOP 1 loan_id FROM dbo.loan WHERE mem_id=?",mem_id)
        if cur.fetchone():
            raise ValueError("Cannot delete a member with loan history.")
        cur.execute("DELETE FROM dbo.member_contact WHERE mem_id=?",mem_id)
        cur.execute("DELETE FROM dbo.member WHERE mem_id=?",mem_id)
        return cur.rowcount
