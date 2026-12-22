import re


def to_number(price): 
    p=re.sub(r"[^\d.,]" , "" , price)
    p=p.replace(",",".")
    return float(p), "%" in price


def find_unknown(draft: str, chunks: list[str]) -> list[str]:
    words=re.findall(r"(?:https?://|www\.)\S+" , draft)
    draftprices=re.findall(r"(?:[€$£₺]\s?\d+(?:[.,]\d+)?|\d+(?:[.,]\d+)?\s?(?:[€$£₺%]|ευρ[ώω]|euros?|EUR|TL|lira))" , draft , flags=re.IGNORECASE)
    chunk= "\n\n".join(chunks)
    prices=re.findall(r"(?:[€$£₺]\s?\d+(?:[.,]\d+)?|\d+(?:[.,]\d+)?\s?(?:[€$£₺%]|ευρ[ώω]|euros?|EUR|TL|lira))" , chunk , flags=re.IGNORECASE)
    phones=re.findall(r"(\+?\d[\d -]{6,}\d)" , draft)
    chunk_digits= re.sub(r"\D", "", chunk)
    errors=[]
    chunkprices= []
    for price in prices:
        chunkprices.append(to_number(price))
    for p in draftprices:
        s=to_number(p)
        if s not in chunkprices:
            errors.append(p)
    for phone in phones:
        digits=re.sub(r"\D", "", phone)
        if digits.startswith("30") and len(digits)==12:
            digits=digits[2:]
        if digits not in chunk_digits:
            errors.append(phone)
    for link in words:
        cleared=link.rstrip(".,!?;):")
        if cleared not in chunk:
            errors.append(cleared)
    return errors