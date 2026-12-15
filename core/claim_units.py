"""Explicit finite unit vocabulary; all other units remain exact-match only."""
from decimal import Decimal, localcontext
from fractions import Fraction

SCALES={"":0,"_thousand":3,"_million":6,"_billion":9}
# No currency exchange, guessing abbreviations, or rounding.
BASES=("USD","EUR","GBP","CAD","AUD","JPY","CHF","CNY","count")
UNITS={base+suffix:(base,exp) for base in BASES for suffix,exp in SCALES.items()}
UNITS.update({"%":("percent",0),"percent":("percent",0),
              "bps":("percent",-2),"basis_points":("percent",-2),
              "ratio_fraction":("percent",2)})

def definition(unit):
    return UNITS.get(unit,(unit,0))

def normalize(unit,value):
    base,exponent=definition(unit)
    # Input max 15 integer digits, six fractional digits and scale 10^9.
    # An isolated high-precision context preserves all digits.
    with localcontext() as ctx:
        ctx.prec=50
        number=Decimal(value).scaleb(exponent)
        text=format(number,"f")
        if "." in text:text=text.rstrip("0").rstrip(".")
        if number==0:text="0"
    return {"unit":base,"value":text}

def rational(unit,value):
    base,exp=definition(unit)
    divisor=10**(-exp) if exp<0 else 1
    multiplier=10**exp if exp>=0 else 1
    return base,Fraction(value)*Fraction(multiplier,divisor)

def rational_text(value):
    """Exact decimal expansion; independent of Decimal normalization."""
    quotient,remainder=divmod(abs(value.numerator),value.denominator)
    out=str(quotient)
    if remainder:
        digits=[]
        while remainder:
            digit,remainder=divmod(remainder*10,value.denominator)
            digits.append(str(digit))
            if len(digits)>30:raise ValueError("Nonterminating unit conversion.")
        out+="."+"".join(digits)
    return ("-" if value<0 else "")+out

def independently_normalized(unit,value):
    base,number=rational(unit,value)
    return {"unit":base,"value":rational_text(number)}
