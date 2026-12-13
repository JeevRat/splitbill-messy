from app.currency_utils import parse_money


def balances_for(expenses, members):
    balances = {member: 0 for member in members}
    for expense in expenses:
        amount = parse_money(expense["amount"])
        participants = expense["participants"] or list(members)
        count = len(participants)
        balances[expense["payer"]] = balances[expense["payer"]] + amount

        if amount % 100 == 0:
            whole_rupees = amount // 100
            base, remainder = divmod(whole_rupees, count)
            shares = [(base + (1 if index < remainder else 0)) * 100
                      for index in range(count)]
        else:
            base, remainder = divmod(amount, count)
            shares = [base + (1 if index < remainder else 0)
                      for index in range(count)]

        for person, share in zip(participants, shares, strict=True):
            balances[person] -= share
    return balances


def settle(expenses, members):
    balances = balances_for(expenses, members)
    debtors = [(-balances[name], name) for name in members if balances[name] < 0]
    creditors = [(balances[name], name) for name in members if balances[name] > 0]
    transfers = []
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        owed, debtor = debtors[i]
        due, creditor = creditors[j]
        paid = min(owed, due)
        rendered = f"{paid // 100}.{paid % 100:02d}"
        transfers.append({"from": debtor, "to": creditor, "amount": rendered})
        owed -= paid
        due -= paid
        debtors[i] = (owed, debtor)
        creditors[j] = (due, creditor)
        if owed <= 0:
            i += 1
        if due <= 0:
            j += 1
    return transfers
