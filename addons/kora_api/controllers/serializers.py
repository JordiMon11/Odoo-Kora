"""Conversión de registros de Odoo al formato JSON del contrato de la API Kora."""

PLACEHOLDER_IMAGE = "/placeholder.png"


def iso(value):
    return value.isoformat(timespec="seconds") if value else None


def opt(value):
    """Los campos vacíos de Odoo (False) se devuelven como null."""
    return value if value not in (False, "") else None


def user_data(user):
    return {
        "id": user.id,
        "name": user.name,
        "username": opt(user.kora_username),
        "email": opt(user.email) or user.login,
        "role": "ADMIN" if user.kora_is_admin() else "USER",
        "address": opt(user.partner_id.street),
        "photoUrl": opt(user.kora_photo_url),
    }


def product_data(template):
    return {
        "id": template.id,
        "name": template.name,
        "description": opt(template.description_sale),
        "price": template.list_price,
        "category": category_name(template),
        "brand": opt(template.kora_brand),
        "gender": opt(template.kora_gender),
        "images": template.kora_image_urls(),
        "sizes": [
            {"sizeId": variant.kora_size_value_id.id, "size": variant.kora_size_value_id.name, "stock": variant.kora_stock}
            for variant in template.kora_size_variants()
        ],
    }


def category_name(template):
    """El nombre de la categoría, o null si es la categoría raíz por defecto."""
    root = template.env.ref("product.product_category_all", raise_if_not_found=False)
    return None if not template.categ_id or template.categ_id == root else template.categ_id.name


def main_image(template):
    urls = template.kora_image_urls()
    return urls[0] if urls else PLACEHOLDER_IMAGE


def bag_data(bag):
    if not bag:
        return None
    return {
        "id": bag.uuid,
        "status": bag.state,
        "items": [
            {
                "id": line.id,
                "quantity": line.quantity,
                "productId": line.product_id.product_tmpl_id.id,
                "productName": line.product_id.name,
                "productPrice": line.product_id.lst_price,
                "productImage": main_image(line.product_id.product_tmpl_id),
                "sizeId": line.product_id.kora_size_value_id.id or None,
                "size": opt(line.product_id.kora_size_value_id.name),
            }
            for line in bag.line_ids
        ],
    }


def order_item_data(line):
    urls = line.product_id.product_tmpl_id.kora_image_urls()
    return {
        "id": line.id,
        "productName": line.product_id.product_tmpl_id.name or "Producto",
        "productImage": urls[0] if urls else "",
        "sizeName": line.product_id.kora_size_value_id.name or "—",
        "quantity": int(line.product_uom_qty),
        "unitPrice": line.price_unit,
        "subtotal": line.price_unit * line.product_uom_qty,
    }


def order_data(order, with_items=True, with_customer=True):
    user = order.kora_user_id
    partner = order.partner_id
    return {
        "id": order.id,
        "reference": order.name,
        "date": iso(order.date_order),
        "total": order.amount_total,
        "status": order.kora_status or "PENDING",
        "deliveryDays": order.kora_delivery_days or 7,
        "items": [order_item_data(line) for line in order.kora_product_lines()] if with_items else None,
        "userName": (user.name or partner.name or "") if with_customer else "",
        "userEmail": (user.login or partner.email or "") if with_customer else "",
        "userAddress": (order.kora_shipping_address or partner.street or "") if with_customer else "",
        **promo_fields(order),
    }


def promo_fields(order):
    """Campos de promoción que la web ya tiene en su tipo Order (api/order/route.ts)."""
    promo = order.kora_promotion_id
    if not promo or not order.kora_discount:
        return {}
    return {
        "promoCode": promo.code,
        "promoDescription": opt(promo.description),
        "promoDiscountType": promo.discount_type,
        "promoDiscountValue": promo.discount_value,
        "promoSaving": round(order.kora_discount, 2),
    }


def review_data(review):
    return {
        "id": review.id,
        "userId": review.user_id.id,
        "userName": review.user_id.name,
        "rating": review.rating,
        "comment": opt(review.comment),
        "createdAt": iso(review.create_date),
    }


def wishlist_data(item):
    template = item.product_tmpl_id
    return {
        "productId": template.id,
        "name": template.name,
        "price": template.list_price,
        "category": category_name(template),
        "image": main_image(template),
        "addedAt": iso(item.create_date),
    }


def promotion_data(promo):
    return {
        "id": promo.id,
        "code": promo.code,
        "description": opt(promo.description),
        "discountType": promo.discount_type,
        "discountValue": promo.discount_value,
        "minOrderAmount": promo.min_order_amount or None,
        "maxUses": promo.max_uses or None,
        "currentUses": promo.current_uses,
        "startDate": iso(promo.start_date),
        "endDate": iso(promo.end_date),
        "active": promo.is_active,
        "applicableCategory": opt(promo.applicable_category),
        "valid": promo.is_valid,
    }


def report_data(report):
    return {
        "id": report.id,
        "name": opt(report.name),
        "email": report.email,
        "subject": opt(report.subject),
        "message": report.message,
        "status": report.status,
        "createdAt": iso(report.create_date),
        "adminReply": opt(report.admin_reply),
        "repliedAt": iso(report.replied_at),
    }
