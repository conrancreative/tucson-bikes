"""Build one transactional research-only schema script for a fresh beta project."""
import re
from pathlib import Path
ROOT=Path(__file__).resolve().parent
FILES=['25_product_feedback.sql','26_product_events.sql','27_anonymous_visitors.sql',
 '28_product_event_interactions.sql','29_route_research_links.sql','30_route_research_requests.sql',
 '31_feedback_research_workflow.sql','32_research_reporting.sql','33_event_delivery_metadata.sql','34_research_retention.sql','35_route_preferences.sql']
def build():
 parts=['-- ONLY run in the new tucson-bikes-beta project after verifying its dashboard project name.',
        '-- Research schema only: no GIS/crime import, no local data, no scheduled deletions.',
        '-- Detailed retention: 180 days. The maintenance job is configured separately.','begin;']
 for name in FILES:
  text=(ROOT/'sql'/name).read_text()
  text=re.sub(r'^\s*(begin|commit);\s*$', '',text,flags=re.M|re.I)
  parts.extend(['\n-- Source: sql/'+name,text.strip()])
 parts.append('commit;\n')
 return '\n'.join(parts)
if __name__=='__main__':
 path=ROOT/'sql/beta_research_bootstrap.sql';path.write_text(build());print('Prepared',path)
