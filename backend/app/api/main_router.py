from fastapi import APIRouter
from . import diff_router, linear_router, fixed_router, dlct_router, sbox_router, roundfunc_router, dl_decomp_router, dl_research_router, results_router

api_router = APIRouter()
api_router.include_router(diff_router.router)
api_router.include_router(linear_router.router)
api_router.include_router(fixed_router.router)
api_router.include_router(dlct_router.router)
api_router.include_router(sbox_router.router)
api_router.include_router(roundfunc_router.router)
api_router.include_router(dl_decomp_router.router)
api_router.include_router(dl_research_router.router)
api_router.include_router(results_router.router)
