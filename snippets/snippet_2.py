for destino in destinos:
    for paquete in paquetes:
        for idioma in idiomas:
            plantilla = generar_plantilla(
                destino=destino,
                paquete=paquete,
                idioma=idioma,
                placeholders=["[CUSTOMER_NAME]", "[TOUR_GUIDE]"],
                temperature=0.2,
            )
            guardar_borrador(plantilla, meta={"destino": destino, "paquete": paquete, "idioma": idioma})