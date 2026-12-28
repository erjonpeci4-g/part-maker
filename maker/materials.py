"""What each material can take. Handbook values for common grades, in N, mm and kg."""

MATERIALS = {
    # stiffness (N/mm2), sideways squeeze, stress where it bends for good (N/mm2), weight (kg/mm3)
    'steel': dict(name='steel (S235)', E=210000, nu=0.30, yield_=235, density=7.85e-6),
    'stainless': dict(name='stainless steel (304)', E=193000, nu=0.29, yield_=205, density=8.00e-6),
    'aluminium': dict(name='aluminium (6061-T6)', E=69000, nu=0.33, yield_=240, density=2.70e-6),
    # Printed plastic is weaker between its layers, so this is below the 50-60 on a PLA datasheet.
    'pla': dict(name='printed plastic (PLA)', E=3000, nu=0.36, yield_=35, density=1.24e-6),
}
G = 9.81  # one kilogram pulls with 9.81 newtons
