from tapi.src.database.pool import new_conn


class CreateSchema:
  def __init__(self, schema: str):
    self.schema = schema

  async def create(self):
    async with new_conn() as conn:
      await conn.execute(self.schema)


asclavia_scheme2_telephone = CreateSchema(
  schema='''

'''
)
class AsclaviaSchema2Telephone(CreateSchema):

