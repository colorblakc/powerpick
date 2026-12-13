"""Database records for accounts, products, orders, payments and customer content."""
from django.conf import settings
from django.db import models


class AdminProfile(models.Model):
    """Staff contact details; Django authentication remains the credential authority."""
    id = models.BigAutoField(primary_key=True, db_column="a_id")
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, db_column="a_login_id")
    name = models.CharField(max_length=120, blank=True, db_column="a_name")
    gender = models.CharField(max_length=1, blank=True, db_column="a_gender")
    phone = models.CharField(max_length=16, blank=True, db_column="a_phone")
    address = models.TextField(max_length=500, blank=True, db_column="a_addrs")
    created_at = models.DateTimeField(auto_now_add=True, db_column="a_created_at")
    updated_at = models.DateTimeField(auto_now=True, db_column="a_updated_at")

    class Meta:
        db_table = "admin"
        verbose_name = "admin profile"

    def __str__(self):
        return self.name or self.user.get_username()


AVATAR_CHOICES = [(f"{prefix}{number}", f"{label} {number}")
                  for prefix, label in (("m", "Male avatar"), ("f", "Female avatar"))
                  for number in range(1, 6)] + [("b1", "Botpfp portrait")]


class Profile(models.Model):
    """Saved delivery details belong to one login and can change between orders."""
    id = models.BigAutoField(primary_key=True, db_column="c_id")
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, db_column="c_login_id")
    # `address` is the formatted text of the fields below, kept so older code and records still read it.
    address = models.TextField(max_length=500, blank=True, db_column="c_addrs")
    phone = models.CharField(max_length=16, blank=True, db_column="c_phone")
    name = models.CharField(max_length=120, blank=True, db_column="c_name")
    line1 = models.CharField(max_length=120, blank=True, db_column="c_line1")
    line2 = models.CharField(max_length=120, blank=True, db_column="c_line2")
    city = models.CharField(max_length=60, blank=True, db_column="c_city")
    state = models.CharField(max_length=60, blank=True, db_column="c_state")
    pincode = models.CharField(max_length=6, blank=True, db_column="c_pincode")
    avatar = models.CharField(max_length=2, choices=AVATAR_CHOICES, blank=True, default="", db_column="c_avatar")

    gender = models.CharField(max_length=1, blank=True, db_column="c_gender")

    class Meta:
        db_table = "customer"

    @property
    def avatar_filename(self):
        """Allow only known filenames, including when reading an older database row."""
        if self.avatar in dict(AVATAR_CHOICES):
            return f"store/avatars/{self.avatar}.webp"
        return ""


class Category(models.Model):
    name = models.CharField(max_length=80, unique=True)

    def __str__(self):
        return self.name


class Product(models.Model):
    id = models.BigAutoField(primary_key=True, db_column="p_id")
    # PROTECT prevents deleting a category that still contains products.
    category = models.ForeignKey(Category, on_delete=models.PROTECT, db_column="p_category")
    name = models.CharField(max_length=140, unique=True, db_column="p_name")
    brand = models.CharField(max_length=80, db_column="p_brand")
    description = models.TextField(db_column="p_description")
    specs = models.TextField(db_column="p_specs")
    price = models.DecimalField(max_digits=10, decimal_places=2, db_column="p_price")
    stock = models.PositiveIntegerField(default=0, db_column="p_stock")
    available = models.BooleanField(default=True, db_column="p_available")
    image = models.ImageField(upload_to="products/", blank=True, db_column="p_image")
    # Products with the same group name and brand appear together as options.
    variant_group = models.CharField(max_length=140, blank=True, help_text="Use the same group name for options of the same product and brand.", db_column="p_variant_group")
    variant_label = models.CharField(max_length=80, blank=True, help_text="For example, 2.5 mm² or 4 modules.", db_column="p_variant_label")

    class Meta:
        db_table = "product"

    def __str__(self):
        return self.name


class Order(models.Model):
    id = models.BigAutoField(primary_key=True, db_column="o_id")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_column="o_user_id")
    token = models.UUIDField(unique=True, db_column="o_token")
    # The delivery details are copied here at checkout, so a later move on the profile does not change old orders.
    address = models.TextField(db_column="o_addrs")
    phone = models.CharField(max_length=16, db_column="o_phone")
    name = models.CharField(max_length=120, blank=True, db_column="o_name")
    line1 = models.CharField(max_length=120, blank=True, db_column="o_line1")
    line2 = models.CharField(max_length=120, blank=True, db_column="o_line2")
    city = models.CharField(max_length=60, blank=True, db_column="o_city")
    state = models.CharField(max_length=60, blank=True, db_column="o_state")
    pincode = models.CharField(max_length=6, blank=True, db_column="o_pincode")
    created = models.DateTimeField(auto_now_add=True, db_column="o_date")
    status = models.CharField(max_length=20, default="Pending", db_column="o_status")
    total = models.DecimalField(max_digits=12, decimal_places=2, db_column="o_total_amt")

    class Meta:
        db_table = "order"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name="items", on_delete=models.CASCADE)
    product = models.ForeignKey(Product, null=True, on_delete=models.SET_NULL)
    # A receipt keeps the name and price agreed at purchase time.
    name = models.CharField(max_length=140)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()


class Payment(models.Model):
    id = models.BigAutoField(primary_key=True, db_column="pay_id")
    order = models.OneToOneField(Order, on_delete=models.PROTECT, db_column="o_id")
    method = models.CharField(max_length=12, db_column="pay_method")
    status = models.CharField(max_length=20, default="Unpaid", db_column="pay_status")
    gateway_order = models.CharField(max_length=100, blank=True, db_column="pay_gateway_order")
    reference = models.CharField(max_length=100, blank=True, db_column="pay_reference")

    amount = models.DecimalField(max_digits=12, decimal_places=2, db_column="pay_amount")
    created = models.DateTimeField(auto_now_add=True, db_column="pay_date")

    class Meta:
        db_table = "payment"

    def save(self, *args, **kwargs):
        # Keep the amount owed with the payment, including code that creates it outside checkout.
        if self._state.adding and self.amount is None:
            self.amount = self.order.total
        super().save(*args, **kwargs)


class FAQ(models.Model):
    id = models.BigAutoField(primary_key=True, db_column="chat_id")
    # Staff can update the assistant's answers without changing the program.
    category = models.CharField(max_length=80, db_column="chat_category")
    question = models.CharField(max_length=220, unique=True, db_column="chat_question")
    answer = models.TextField(db_column="chat_response")

    rules = models.TextField(blank=True, default="", db_column="chat_rules",
                             help_text="Optional matching keywords for this answer.")
    status = models.BooleanField(default=True, db_column="chat_status", verbose_name="active")
    updated_at = models.DateTimeField(auto_now=True, db_column="chat_updated_at")
    created_at = models.DateTimeField(auto_now_add=True, db_column="chat_created_at")

    class Meta:
        db_table = "ai_chatbot"
        verbose_name = "chatbot answer"

    def __str__(self):
        return self.question


class Wishlist(models.Model):
    """A customer's saved products, kept separate from the cart."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="wishlist", on_delete=models.CASCADE)
    product = models.ForeignKey(Product, related_name="wishlisted", on_delete=models.CASCADE)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "product"], name="one_wishlist_entry")]
        ordering = ["-created"]


class Review(models.Model):
    """One rating and short note per customer per product."""
    product = models.ForeignKey(Product, related_name="reviews", on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField(choices=[(n, str(n)) for n in range(1, 6)])
    title = models.CharField(max_length=80, blank=True)
    body = models.TextField(max_length=1000)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["product", "user"], name="one_review_per_customer")]
        ordering = ["-created"]


def _diagram_alias(field):
    """Expose the names used on the ER diagram without duplicating stored values."""
    return property(lambda self: getattr(self, field),
                    lambda self, value: setattr(self, field, value))


# The project's existing Django API keeps its descriptive names; these aliases
# provide the exact labels in the submitted diagram on model instances.
for _model, _mapping in (
    (AdminProfile, {"a_id": "id", "a_login_id": "user_id", "a_name": "name",
                    "a_gender": "gender", "a_phone": "phone", "a_addrs": "address"}),
    (Profile, {"c_id": "id", "c_login_id": "user_id", "c_name": "name",
               "c_gender": "gender", "c_phone": "phone", "c_addrs": "address", "c_city": "city"}),
    (Product, {"p_id": "id", "p_name": "name", "p_category": "category_id",
               "p_price": "price", "p_description": "description", "p_stock": "stock", "p_image": "image"}),
    (Order, {"o_id": "id", "o_total_amt": "total", "o_date": "created",
             "o_status": "status", "o_phone": "phone"}),
    (Payment, {"pay_id": "id", "o_id": "order_id", "pay_amount": "amount",
               "pay_method": "method", "pay_status": "status", "pay_date": "created"}),
    (FAQ, {"chat_id": "id", "chat_rules": "rules", "chat_question": "question", "chat_response": "answer"}),
):
    for _alias, _field in _mapping.items():
        setattr(_model, _alias, _diagram_alias(_field))

# Credentials are kept by Django's user record. Never create a second plaintext
# password column; the diagram's password attribute exposes the stored hash.
AdminProfile.a_email = property(lambda self: self.user.email)
AdminProfile.a_password = property(lambda self: self.user.password)
Profile.c_email = property(lambda self: self.user.email)


def _customer_id(user):
    try:
        return user.profile.pk
    except Profile.DoesNotExist:
        return None


Order.c_id = property(lambda self: _customer_id(self.user))
Payment.c_id = property(lambda self: _customer_id(self.order.user))
Order.o_quantity = property(lambda self: sum(item.quantity for item in self.items.all()))


def _single_order_product_id(order):
    """A multi-product order has no single p_id; all products live in items."""
    ids = list(order.items.values_list("product_id", flat=True)[:2])
    return ids[0] if len(ids) == 1 else None


Order.p_id = property(_single_order_product_id)
