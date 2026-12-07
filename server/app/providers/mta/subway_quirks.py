def route_ids_for_stop(id: str) -> list[str]:
    routes = []

    if id.startswith("1"):
        routes.append("1")
        if id in ("120", "123", "127", "128", "132", "137"):
            routes.extend(["2", "3"])
    
    if id.startswith("2"):
        if id <= "247":
            routes.append("2")
            if id >= "213" and id <= "222":
                routes.append("5")
            if id >= "224" and id <= "239":
                routes.append("3")
            if id in ("234", "235", "239"):
                routes.extend(["4", "5"])
            if id >= "241":
                routes.append("5")
        else:
            routes.append("3")
            if id == "250":
                routes.append("4")
    
    if id.startswith("3"):
        routes.append("3")
    
    if id.startswith("4"):
        routes.append("4")
        if id >= "416" and id <= "423":
            routes.append("5")

    if id.startswith("5"):
        routes.append("5")

    if id.startswith("6"):
        routes.append("6")
        if id >= "601" and id <= "608":
            routes.append("6X")
        if id in ("613", "619"):
            routes.append("6X")
        if id in ("621", "626", "629", "631", "635", "640"):
            routes = ["4", "5", "6"]

    if id.startswith("7"):
        routes.append("7")
        if id in ("701", "702", "707"):
            routes.append("7X")
        if id >= "710" and id <= "718":
            routes.append("7X")

    if id.startswith("9"):
        routes.append("GS")

    if id.startswith("A"):
        if id >= "A09" and id <= "A55":
            if id in ("A09", "A27", "A28", "A31", "A32", "A34"):
                routes.append("A")
            if id >= "A36" and id <= "A42":
                routes.append("A")
            if id in ("A46", "A48", "A51", "A55"):
                routes.append("A")
            if id in ("A15", "A24"):
                routes.extend(["A", "C", "B", "D"])
            else:
                if id >= "A14" and id <= "A24":
                    routes.append("B")
                routes.append("C")
            if id >= "A25" and id <= "A34":
                routes.append("E")
            if id == "A41":
                routes.append("F")
            if id == "A42":
                routes.append("G")
        else:
            routes.append("A")

    if id.startswith("B"):
        if id >= "B06" and id <= "B10":
            routes.append("M")
        if id >= "B12" and id <= "B23":
            routes.append("D")
        if id == "B08":
            routes.append("Q")

    if id.startswith("D"):
        if id in ("D18", "D19"): 
            routes.extend(["F", "M"])
        elif id <= "D22":
            if id >= "D03":
                routes.append("B")
            routes.append("D")
            if id == "D14":
                routes.append("E")
            if id in ("D15", "D16", "D17", "D20", "D21"):
                routes.extend(["F", "M"])
        else:
            if id in ("D24", "D25", "D26", "D28", "D31", "D35", "D39", "D40"):
                routes.append("B")
            if id == "D42":
                routes.append("F")
            if id == "D43":
                routes.extend(["D", "F", "N"])
            routes.append("Q")

    if id.startswith("E"):
        routes.append("E")

    if id.startswith("F"):
        if id in ("F06", "F09", "F11", "F12"):
            routes.append("E")
        routes.append("F")
        if id >= "F20" and id <= "F27":
            routes.append("G")

    if id.startswith("G"):
        if id >= "G22":
            routes.append("G")
        else:
            if id >= "G05" and id <= "G06":
                routes.extend(["E", "J", "Z"])
            if id == "G07":
                routes.append("E")
            if id in ("G08", "G14", "G21"):
                routes.extend(["E", "F"])
            if id >= "G08" and id <= "G20":
                routes.extend(["M", "R"])
            if id == "G21":
                routes.append("R")

    if id.startswith("H"):
        if id <= "H11":
            routes.append("A")
        if id == "H04" or id >= "H12":
            routes.append("H")

    if id.startswith("J"):
        routes.append("J")
        if id in ("J12", "J14", "J15", "J18", "J20", "J21", "J23", "J24", "J27", "J28", "J30"):
            routes.append("Z")

    if id.startswith("L"):
        routes.append("L")

    if id.startswith("M"):
        if id >= "M11":
            routes.append("J")
        if id == "M11" or id >= "M16":
            routes.append("Z")
        if id <= "M18":
            routes.append("M")

    if id.startswith("N"):
        routes.append("N")

    if id.startswith("Q"):
        if id == "Q01":
            routes.append("N")
        routes.append("Q")

    if id.startswith("R"):
        has_n = False
        has_q = False
        has_r = False
        has_w = False

        if id <= "R09":
            has_n = True
            has_w = True

        if id >= "R10" and id <= "R17":
            has_n = True
            has_r = True
            has_w = True

        if id in ("R14", "R16", "R17"):
            has_q = True

        if id >= "R18" and id <= "R19":
            has_n = True
            has_w = True

        if id == "R20":
            has_n = True
            has_q = True
            has_r = True
            has_w = True

        if id >= "R21" and id <= "R27":
            has_r = True
            has_w = True

        if id >= "R28":
            has_r = True

        if id == "R30":
            routes.append("B")
            has_q = True

        if id in ("R31", "R36"):
            routes.append("D")
            has_n = True

        if id == "R41":
            has_n = True

        if has_n:
            routes.append("N")
        if has_q:
            routes.append("Q")
        if has_r:
            routes.append("R")
        if has_w:
            routes.append("W")

    if id.startswith("S"):
        if id <= "S04":
            routes.append("FS")
        else:
            routes.append("SI")

    return routes