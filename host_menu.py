from pathlib import Path


def reject(conn , approval_id):
    row=conn.execute("UPDATE menu_approvals SET status='rejected' WHERE id=%s AND status='waiting' RETURNING id" , (approval_id,)).fetchone()
    conn.commit()
    return row is not None

def save_area(conn , approval_id , area):
    row=conn.execute("UPDATE menu_approvals SET area=%s WHERE id=%s AND status='waiting' RETURNING id" , (area,approval_id,)).fetchone()
    conn.commit()
    return row is not None

def save_restaurant(conn , approval_id , restaurant):
    row=conn.execute("UPDATE menu_approvals SET restaurant=%s WHERE id=%s AND status='waiting' RETURNING id" , (restaurant,approval_id,)).fetchone()
    conn.commit()
    return row is not None

def ask_name(conn , approval_id , message_id):
    row=conn.execute("UPDATE menu_approvals SET question_id=%s WHERE id=%s AND status='waiting' RETURNING id" , (message_id,approval_id,)).fetchone()
    conn.commit()
    return row is not None

def guest_name(conn , approval_id):
    row=conn.execute("""
        SELECT p.restaurant FROM menu_photos p
        JOIN menu_approvals a ON p.chat_id = a.chat_id AND p.message_id = ANY(a.message_ids)
        WHERE a.id=%s AND p.restaurant IS NOT NULL
        ORDER BY p.message_id DESC LIMIT 1
        """ , (approval_id,)).fetchone()
    conn.commit()
    if row is None:
        return None
    return row[0]

def approve(conn , approval_id , restaurant , type):
    row=conn.execute("UPDATE menu_approvals SET restaurant=%s , type=%s , status='approved' WHERE id=%s AND status='waiting' RETURNING id" , (restaurant,type,approval_id,)).fetchone()
    conn.commit()
    return row is not None

def get_areas():
    path=Path("data/restaurants.txt")
    text = path.read_text(encoding="utf-8")
    parts = text.splitlines()
    areas=[]
    for r in parts:   
        x=r.split(" | ")
        area=x[1]
        if area not in areas:
            areas.append(area)
    return areas

def area_keyboard(approval_id , areas):
    buttons=[]
    for i , area in enumerate(areas):
        buttons.append({"text": area , "callback_data": f"menu:area:{approval_id}:{i}"})
    rows=[]
    for start in range(0 , len(buttons) , 3):
        rows.append(buttons[start:start+3])
    return{"inline_keyboard": rows}

def restaurant_keyboard(approval_id , names):
    buttons=[]
    for i , name in enumerate(names):
        buttons.append({"text": name , "callback_data": f"menu:place:{approval_id}:{i}"})
    rows=[]
    for start in range(0 , len(buttons) , 2):
        rows.append(buttons[start:start+2])
    rows.append([{"text": "➕ Καινούργιο" , "callback_data": f"menu:new:{approval_id}"}])
    return{"inline_keyboard": rows}
    

def get_restaurants(area):
    path=Path("data/restaurants.txt")
    text = path.read_text(encoding="utf-8")
    parts = text.splitlines()
    names=[]
    for r in parts:   
        x=r.split(" | ")
        name=x[0]
        if x[1] == area:
            names.append(name)
    return names

def get_type(area , restaurant):
    path=Path("data/restaurants.txt")
    text = path.read_text(encoding="utf-8")
    for r in text.splitlines():
        x=r.split(" | ")
        if x[0] == restaurant and x[1] == area:
            return x[2]

def get_types():
    path=Path("data/restaurants.txt")
    text = path.read_text(encoding="utf-8")
    types=[]
    for r in text.splitlines():
        x=r.split(" | ")
        for type in x[2].split(","):
            if type not in types:
                types.append(type)
    return types

def type_keyboard(approval_id):
    buttons=[]
    for i , type in enumerate(get_types()):
        buttons.append({"text": type , "callback_data": f"menu:type:{approval_id}:{i}"})
    rows=[]
    for start in range(0 , len(buttons) , 3):
        rows.append(buttons[start:start+3])
    return {"inline_keyboard": rows}

def menu_name(conn , question_id , text):
    row=conn.execute("SELECT id FROM menu_approvals WHERE question_id=%s" , (question_id,)).fetchone()
    conn.commit()
    if row is None:
        return "Αυτή η ειδοποίηση δεν είναι πια ενεργή." , None
    name=" ".join(text.split())
    if not name or len(name) > 60:
        return "Το όνομα πρέπει να είναι μέχρι 60 γράμματα. Κάνε πάλι reply στο ίδιο μήνυμα." , None
    if save_restaurant(conn , row[0] , name):
        return f"🍽️ {name}\nΤι είδος είναι;" , type_keyboard(row[0])
    return "Έχει ήδη καταχωρηθεί" , None

def menu_button(conn , data , message_id):
    parts=data.split(":")
    action=parts[1]
    approval_id=parts[2]
    if action =="no":
        if reject(conn , approval_id):
            return "❌ Δεν μπήκε στα μενού" , None
        else:
            return "Έχει ήδη καταχωρηθεί" , None
    if action=="yes":
        keyboard=area_keyboard(approval_id , get_areas())
        return "Σε ποια περιοχή είναι;" , keyboard
    if action=="area":
        area=get_areas()[int(parts[3])]
        if save_area(conn , approval_id , area):
            keyboard=restaurant_keyboard(approval_id , get_restaurants(area))
            return  f"📍 {area}\nΠοιο εστιατόριο είναι;" , keyboard
        else:
            return "Έχει ήδη καταχωρηθεί" , None
    if action=="place":
        row=conn.execute("SELECT area FROM menu_approvals WHERE id=%s" , (approval_id,)).fetchone()
        names=get_restaurants(row[0])
        name=names[int(parts[3])]
        if approve(conn , approval_id , name , get_type(row[0] , name)):
            return f"✅ Εγκρίθηκε για: {name}" , None
        else:
            return "Έχει ήδη καταχωρηθεί" , None
    if action=="new":
        if not ask_name(conn , approval_id , message_id):
            return "Έχει ήδη καταχωρηθεί" , None
        name=guest_name(conn , approval_id)
        if name is None:
            return "Κάνε reply σε αυτό το μήνυμα και γράψε το όνομα." , None
        keyboard={"inline_keyboard": [[{"text": f"Κράτα: {name}" , "callback_data": f"menu:keep:{approval_id}"}]]}
        return "Κράτα το όνομα του επισκέπτη, ή κάνε reply σε αυτό το μήνυμα και γράψε άλλο." , keyboard
    if action=="keep":
        name=guest_name(conn , approval_id)
        if save_restaurant(conn , approval_id , name):
            return f"🍽️ {name}\nΤι είδος είναι;" , type_keyboard(approval_id)
        else:
            return "Έχει ήδη καταχωρηθεί" , None
    if action=="type":
        row=conn.execute("SELECT restaurant FROM menu_approvals WHERE id=%s" , (approval_id,)).fetchone()
        type=get_types()[int(parts[3])]
        if approve(conn , approval_id , row[0] , type):
            return f"✅ Εγκρίθηκε για: {row[0]} ({type})" , None
        else:
            return "Έχει ήδη καταχωρηθεί" , None
