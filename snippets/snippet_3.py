def enviar_thank_you(compra):
    plantilla = db.get_template(
        destino=compra.destino,
        paquete=compra.paquete,
        idioma=compra.idioma,
        estado="APPROVED",
    )
    cuerpo = (
        plantilla
        .replace("[CUSTOMER_NAME]", compra.cliente.nombre)
        .replace("[TOUR_GUIDE]", compra.guia.nombre)
        .replace("[FECHA_TOUR]", compra.fecha.strftime("%d/%m/%Y"))
    )
    email_service.send(to=compra.cliente.email, body=cuerpo)